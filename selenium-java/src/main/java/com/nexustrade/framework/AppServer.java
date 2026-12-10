package com.nexustrade.framework;

import java.io.IOException;
import java.net.ServerSocket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.util.Comparator;
import java.util.stream.Stream;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;

/**
 * Starts the real NexusTrade backend (FastAPI + matching engine, which also serves the built React UI) with a
 * brand-new SQLite database, so every test run starts from the same seed data. If -Dbase.url is given the
 * suite tests that already running instance instead.
 */
public final class AppServer {
    private static final Logger LOG = LogManager.getLogger(AppServer.class);
    private static Process process;
    private static Path tmp;
    private static String baseUrl;

    private AppServer() {}

    public static synchronized String baseUrl() {
        if (baseUrl == null) throw new IllegalStateException("AppServer.start() has not run");
        return baseUrl;
    }

    public static synchronized String start() throws Exception {
        if (baseUrl != null) return baseUrl;
        String external = Config.get("base.url", "");
        if (!external.isBlank()) {
            baseUrl = external.replaceAll("/+$", "");
            LOG.info("Testing an external instance: {}", baseUrl);
            return baseUrl;
        }

        Path root = projectRoot();
        ensureUiBuilt(root);
        int port = freePort();
        tmp = Files.createTempDirectory("nexustrade-selenium-java-");
        ProcessBuilder pb = new ProcessBuilder(Config.get("app.python", "python3"), "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1", "--port", String.valueOf(port), "--log-level", Config.get("backend.log.level", "warning"));
        pb.directory(root.toFile());
        pb.environment().put("DATABASE_URL", "sqlite:///" + tmp.resolve("test.db"));
        pb.environment().put("NEXUS_BCRYPT_ROUNDS", "4");               // faster hashing - tests only
        pb.environment().put("NEXUS_JWT_SECRET", "selenium-test-secret-0123456789abcdef");
        pb.redirectErrorStream(true);
        pb.redirectOutput(tmp.resolve("backend.log").toFile());
        process = pb.start();
        String url = "http://127.0.0.1:" + port;
        LOG.info("Starting backend on {} (fresh database in {})", url, tmp);
        waitUntilReady(url + "/api/v1/market/symbols", 60);
        baseUrl = url;
        return baseUrl;
    }

    /** The backend's own output (set -Dbackend.log.level=info to include every request with its status code) is kept next to the test log. */
    private static void keepBackendLog() {
        try {
            Path dir = Paths.get(Config.get("log.dir", "target/logs"));
            Files.createDirectories(dir);
            Files.copy(tmp.resolve("backend.log"), dir.resolve("backend.log"), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            LOG.warn("could not keep the backend log: {}", e.getMessage());
        }
    }

    public static synchronized void stop() {
        if (process != null) {
            process.destroy();
            try {
                if (!process.waitFor(10, java.util.concurrent.TimeUnit.SECONDS)) process.destroyForcibly();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            LOG.info("Backend stopped");
        }
        if (tmp != null) {
            keepBackendLog();
            try (Stream<Path> walk = Files.walk(tmp)) {
                walk.sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete());
            } catch (IOException ignored) {
                // best effort
            }
        }
        process = null;
        tmp = null;
        baseUrl = null;
    }

    /** The repository root: the folder holding app/ and frontend/ (parent of this Maven module). */
    static Path projectRoot() {
        String configured = Config.get("project.root", "");
        if (!configured.isBlank()) return Paths.get(configured).toAbsolutePath();
        Path here = Paths.get("").toAbsolutePath();
        return Files.exists(here.resolve("app").resolve("main.py")) ? here : here.getParent();
    }

    private static void ensureUiBuilt(Path root) throws Exception {
        if (Files.exists(root.resolve("frontend/dist/index.html"))) return;
        LOG.info("frontend/dist is missing - building the web UI (first run only)");
        for (String[] cmd : new String[][]{{"npm", "install", "--no-audit", "--no-fund"}, {"npm", "run", "build"}}) {
            Process p = new ProcessBuilder(cmd).directory(root.resolve("frontend").toFile()).inheritIO().start();
            if (p.waitFor() != 0) throw new IllegalStateException("'" + String.join(" ", cmd) + "' failed");
        }
    }

    private static int freePort() throws IOException {
        try (ServerSocket s = new ServerSocket(0)) {
            return s.getLocalPort();
        }
    }

    private static void waitUntilReady(String url, int seconds) throws Exception {
        HttpClient client = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build();
        long deadline = System.currentTimeMillis() + seconds * 1000L;
        Exception last = null;
        while (System.currentTimeMillis() < deadline) {
            if (process != null && !process.isAlive()) {
                throw new IllegalStateException("backend exited early:\n" + Files.readString(tmp.resolve("backend.log")));
            }
            try {
                HttpResponse<String> r = client.send(HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(2)).build(),
                        HttpResponse.BodyHandlers.ofString());
                if (r.statusCode() == 200) return;
            } catch (Exception e) {
                last = e;
            }
            Thread.sleep(400);
        }
        throw new IllegalStateException("backend did not become ready at " + url + ": " + last);
    }
}
