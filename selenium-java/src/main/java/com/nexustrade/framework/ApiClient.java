package com.nexustrade.framework;

import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * Tiny REST client used ONLY for test preconditions (create data, get a token) and for independent verification of
 * what the UI did. It never drives the behaviour under test.
 */
public class ApiClient {
    public record LoginResult(String token, String userJson) {}

    private static final ObjectMapper JSON = new ObjectMapper();
    // HTTP/1.1 explicitly: the JDK client otherwise attempts an h2c upgrade on plain-http POSTs, which uvicorn rejects
    private final HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build();
    private final String base;
    private String adminToken;

    public ApiClient(String baseUrl) {
        this.base = baseUrl;
    }

    private JsonNode call(String method, String path, Object body, String token) {
        try {
            HttpRequest.Builder b = HttpRequest.newBuilder(URI.create(base + path)).timeout(Duration.ofSeconds(15))
                    .header("Content-Type", "application/json");
            if (token != null) b.header("Authorization", "Bearer " + token);
            b.method(method, body == null ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(body)));
            HttpResponse<String> r = http.send(b.build(), HttpResponse.BodyHandlers.ofString());
            JsonNode node = r.body() == null || r.body().isBlank() ? JSON.nullNode() : JSON.readTree(r.body());
            if (r.statusCode() >= 400) {
                throw new IllegalStateException(method + " " + path + " -> " + r.statusCode() + " " + node);
            }
            return node;
        } catch (IllegalStateException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException(method + " " + path + " failed: " + e.getMessage(), e);
        }
    }

    public LoginResult login(TestAccounts.Account a) {
        JsonNode r = call("POST", "/api/v1/auth/login", Map.of("email", a.email(), "password", a.password()), null);
        return new LoginResult(r.get("access_token").asText(), r.get("user").toString());
    }

    private String adminToken() {
        if (adminToken == null) adminToken = login(TestAccounts.ADMIN).token();
        return adminToken;
    }

    public JsonNode createEmployee(Map<String, Object> body) {
        return call("POST", "/api/v1/employees", body, adminToken());
    }

    public List<JsonNode> listEmployees() {
        List<JsonNode> out = new ArrayList<>();
        call("GET", "/api/v1/employees?search=" + URLEncoder.encode("", StandardCharsets.UTF_8), null, adminToken()).forEach(out::add);
        return out;
    }

    public Optional<JsonNode> findEmployee(String email) {
        return listEmployees().stream().filter(e -> e.get("email").asText().equalsIgnoreCase(email)).findFirst();
    }

    public void deleteEmployee(String id) {
        call("DELETE", "/api/v1/employees/" + id, null, adminToken());
    }
}
