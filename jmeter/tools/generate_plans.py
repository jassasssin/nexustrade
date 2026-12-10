#!/usr/bin/env python3
"""Generates the three JMeter test plans (plans/*.jmx).

The .jmx files are the deliverable and can be opened/edited in the JMeter GUI; this script exists so the three plans
share exactly the same structure and can be regenerated after a change:

    python3 tools/generate_plans.py

Every load parameter is a JMeter property, so one plan serves smoke runs and full runs:
    -Jhost=127.0.0.1 -Jport=8000 -Jusers=20 -Jramp=10 -Jloops=10 -Jthink=100
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "plans"


# ── tiny XML builders ────────────────────────────────────────────────────────
def tree(element: str, children: str = "") -> str:
    return f"{element}\n<hashTree>\n{children}</hashTree>\n" if children else f"{element}\n<hashTree/>\n"


def sprop(name, value):
    return f'<stringProp name="{name}">{escape(str(value))}</stringProp>'


def bprop(name, value):
    return f'<boolProp name="{name}">{"true" if value else "false"}</boolProp>'


def test_plan(name, comment):
    return (
        f'<TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="{escape(name)}" enabled="true">\n'
        f'  {sprop("TestPlan.comments", comment)}\n'
        f'  {bprop("TestPlan.functional_mode", False)}\n  {bprop("TestPlan.serialize_threadgroups", False)}\n'
        '  <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" '
        'testclass="Arguments" testname="User Defined Variables" enabled="true"><collectionProp name="Arguments.arguments"/></elementProp>\n'
        '</TestPlan>')


def http_defaults():
    return tree(
        '<ConfigTestElement guiclass="HttpDefaultsGui" testclass="ConfigTestElement" testname="HTTP Request Defaults" enabled="true">\n'
        '  <elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" testclass="Arguments" '
        'testname="User Defined Variables" enabled="true"><collectionProp name="Arguments.arguments"/></elementProp>\n'
        f'  {sprop("HTTPSampler.domain", "${__P(host,127.0.0.1)}")}\n  {sprop("HTTPSampler.port", "${__P(port,8000)}")}\n'
        f'  {sprop("HTTPSampler.protocol", "http")}\n  {sprop("HTTPSampler.contentEncoding", "UTF-8")}\n'
        f'  {sprop("HTTPSampler.connect_timeout", "5000")}\n  {sprop("HTTPSampler.response_timeout", "20000")}\n'
        '</ConfigTestElement>')


def headers(*pairs):
    items = "".join(
        f'<elementProp name="" elementType="Header">{sprop("Header.name", k)}{sprop("Header.value", v)}</elementProp>' for k, v in pairs)
    return tree(
        '<HeaderManager guiclass="HeaderPanel" testclass="HeaderManager" testname="HTTP Header Manager" enabled="true">\n'
        f'  <collectionProp name="HeaderManager.headers">{items}</collectionProp>\n</HeaderManager>')


def thread_group(name, children, users="${__P(users,20)}", ramp="${__P(ramp,10)}", loops="${__P(loops,10)}"):
    return tree(
        f'<ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="{escape(name)}" enabled="true">\n'
        f'  {sprop("ThreadGroup.on_sample_error", "continue")}\n'
        '  <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" '
        'testclass="LoopController" testname="Loop Controller" enabled="true">\n'
        f'    {bprop("LoopController.continue_forever", False)}\n    {sprop("LoopController.loops", loops)}\n  </elementProp>\n'
        f'  {sprop("ThreadGroup.num_threads", users)}\n  {sprop("ThreadGroup.ramp_time", ramp)}\n'
        f'  {bprop("ThreadGroup.scheduler", False)}\n  {bprop("ThreadGroup.same_user_on_next_iteration", True)}\n'
        '</ThreadGroup>', children)


def once_only(name, children):
    return tree(f'<OnceOnlyController guiclass="OnceOnlyControllerGui" testclass="OnceOnlyController" testname="{escape(name)}" enabled="true"/>', children)


def sampler(name, method, path, body=None, children=""):
    args = ""
    raw = ""
    if body is not None:
        raw = bprop("HTTPSampler.postBodyRaw", True) + "\n  "
        args = ('<elementProp name="" elementType="HTTPArgument">' + bprop("HTTPArgument.always_encode", False) +
                sprop("Argument.value", body) + sprop("Argument.metadata", "=") + '</elementProp>')
    return tree(
        f'<HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="{escape(name)}" enabled="true">\n'
        f'  {raw}<elementProp name="HTTPsampler.Arguments" elementType="Arguments" guiclass="HTTPArgumentsPanel" testclass="Arguments" '
        f'testname="User Defined Variables" enabled="true"><collectionProp name="Arguments.arguments">{args}</collectionProp></elementProp>\n'
        f'  {sprop("HTTPSampler.path", path)}\n  {sprop("HTTPSampler.method", method)}\n'
        f'  {bprop("HTTPSampler.follow_redirects", True)}\n  {bprop("HTTPSampler.use_keepalive", True)}\n'
        f'  {bprop("HTTPSampler.DO_MULTIPART_POST", False)}\n</HTTPSamplerProxy>', children)


def status_is(code):
    # JMeter's HTTP sampler marks every 4xx/5xx as failed. For an EXPECTED error (e.g. 401 for a wrong password) the
    # assertion must "Ignore Status" (assume_success) so that receiving exactly that code counts as a success.
    expected_error = int(code) >= 400
    return tree(
        f'<ResponseAssertion guiclass="AssertionGui" testclass="ResponseAssertion" testname="HTTP status is {code}" enabled="true">\n'
        f'  <collectionProp name="Asserion.test_strings">{sprop("0", code)}</collectionProp>\n  {sprop("Assertion.custom_message", "")}\n'
        f'  {sprop("Assertion.test_field", "Assertion.response_code")}\n  {bprop("Assertion.assume_success", expected_error)}\n'
        '  <intProp name="Assertion.test_type">8</intProp>\n</ResponseAssertion>')


def body_contains(text, label=None):
    return tree(
        f'<ResponseAssertion guiclass="AssertionGui" testclass="ResponseAssertion" testname="{escape(label or "body contains " + text)}" enabled="true">\n'
        f'  <collectionProp name="Asserion.test_strings">{sprop("0", text)}</collectionProp>\n  {sprop("Assertion.custom_message", "")}\n'
        f'  {sprop("Assertion.test_field", "Assertion.response_data")}\n  {bprop("Assertion.assume_success", False)}\n'
        '  <intProp name="Assertion.test_type">16</intProp>\n</ResponseAssertion>')


def json_assert(path, expected=None):
    return tree(
        f'<JSONPathAssertion guiclass="JSONPathAssertionGui" testclass="JSONPathAssertion" testname="JSON {escape(path)}'
        f'{" == " + escape(expected) if expected else " exists"}" enabled="true">\n'
        f'  {sprop("JSON_PATH", path)}\n  {sprop("EXPECTED_VALUE", expected or "")}\n  {bprop("JSONVALIDATION", expected is not None)}\n'
        f'  {bprop("EXPECT_NULL", False)}\n  {bprop("INVERT", False)}\n  {bprop("ISREGEX", False)}\n</JSONPathAssertion>')


def json_extract(var, path):
    return tree(
        f'<JSONPostProcessor guiclass="JSONPostProcessorGui" testclass="JSONPostProcessor" testname="Extract {var}" enabled="true">\n'
        f'  {sprop("JSONPostProcessor.referenceNames", var)}\n  {sprop("JSONPostProcessor.jsonPathExprs", path)}\n'
        f'  {sprop("JSONPostProcessor.match_numbers", "1")}\n  {sprop("JSONPostProcessor.defaultValues", "EXTRACT_FAILED")}\n</JSONPostProcessor>')


def max_duration(ms):
    return tree(
        f'<DurationAssertion guiclass="DurationAssertionGui" testclass="DurationAssertion" testname="Responds within {ms} ms (hard cap)" enabled="true">\n'
        f'  {sprop("DurationAssertion.duration", ms)}\n</DurationAssertion>')


def think_time():
    """Add exactly ONE of these per thread group: a JMeter timer delays EVERY sampler in its scope, wherever it sits."""
    return tree(
        '<UniformRandomTimer guiclass="UniformRandomTimerGui" testclass="UniformRandomTimer" testname="Think time (random)" enabled="true">\n'
        f'  {sprop("ConstantTimer.delay", "${__P(think,50)}")}\n  {sprop("RandomTimer.range", "${__P(thinkrange,100)}")}\n</UniformRandomTimer>')


def plan(name, comment, tg_children, tg_name, **tg_kwargs):
    """<jmeterTestPlan><hashTree> TestPlan <hashTree> defaults + thread group </hashTree></hashTree></jmeterTestPlan>"""
    inner = http_defaults() + thread_group(tg_name, tg_children, **tg_kwargs)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">\n'
            '<hashTree>\n'
            + test_plan(name, comment) + '\n<hashTree>\n' + inner + '</hashTree>\n'
            '</hashTree>\n'
            '</jmeterTestPlan>\n')


# ── scenario 1: login ────────────────────────────────────────────────────────
def login_plan():
    valid = sampler("POST /auth/login (valid credentials)", "POST", "/api/v1/auth/login",
                    '{"email":"trader@nexustrade.com","password":"Trader@123"}',
                    status_is(200) + json_assert("$.access_token") + json_assert("$.user.role", "trader") + max_duration(5000))
    invalid = sampler("POST /auth/login (wrong password)", "POST", "/api/v1/auth/login",
                      '{"email":"trader@nexustrade.com","password":"Wrong@Pass99"}',
                      status_is(401) + body_contains("Invalid email or password", "generic 401 message") + max_duration(5000))
    return plan("NexusTrade - LT-01 Login load",
                "Concurrent users signing in (valid + invalid credentials). bcrypt is CPU-bound, so this is the heaviest endpoint per request.",
                headers(("Content-Type", "application/json")) + valid + invalid + think_time(),   # ONE timer: JMeter timers apply to every sampler in scope
                "Users signing in", users="${__P(users,20)}", loops="${__P(loops,10)}")


# ── scenario 2: order placement ──────────────────────────────────────────────
def trading_plan():
    register = once_only("Each virtual user registers its own account once", sampler(
        "POST /auth/register (new trader per virtual user)", "POST", "/api/v1/auth/register",
        '{"name":"Load Tester","email":"load.${__UUID()}@example.com","password":"LoadTest123"}',
        status_is(201) + json_extract("TOKEN", "$.access_token") + json_assert("$.user.role", "trader") + max_duration(8000)))
    auth_header = headers(("Content-Type", "application/json"), ("Authorization", "Bearer ${TOKEN}"))
    buy = sampler("POST /orders - MARKET BUY 1 AAPL", "POST", "/api/v1/orders",
                  '{"symbol":"AAPL","side":"BUY","type":"MARKET","quantity":1}',
                  status_is(201) + json_assert("$.id") + json_assert("$.side", "BUY") + max_duration(5000))
    sell = sampler("POST /orders - MARKET SELL 1 AAPL", "POST", "/api/v1/orders",
                   '{"symbol":"AAPL","side":"SELL","type":"MARKET","quantity":1}',
                   status_is(201) + json_assert("$.side", "SELL") + max_duration(5000))
    rest = sampler("POST /orders - LIMIT BUY 1 @ 150 (rests in the book)", "POST", "/api/v1/orders",
                   '{"symbol":"AAPL","side":"BUY","type":"LIMIT","price":150,"quantity":1}',
                   status_is(201) + json_assert("$.status", "OPEN") + json_extract("RESTING_ID", "$.id") + max_duration(5000))
    cancel = sampler("DELETE /orders/{id} - cancel the resting order", "DELETE", "/api/v1/orders/${RESTING_ID}", None,
                     status_is(200) + json_assert("$.status", "CANCELLED") + max_duration(5000))
    mine = sampler("GET /orders - my order history", "GET", "/api/v1/orders", None, status_is(200) + max_duration(5000))
    bal = sampler("GET /users/me/balance", "GET", "/api/v1/users/me/balance", None,
                  status_is(200) + json_assert("$.cash_balance") + max_duration(5000))
    return plan("NexusTrade - LT-02 Order placement load",
                "Each virtual user registers an account, then repeatedly: market buy, market sell, rest a limit order, cancel it, read history + balance.",
                register + auth_header + buy + sell + rest + cancel + mine + bal + think_time(),   # ONE timer (timers are scoped, not positional)
                "Traders placing orders", users="${__P(users,20)}", loops="${__P(loops,10)}")


# ── scenario 3: market data reads ────────────────────────────────────────────
def market_plan():
    gets = [
        ("GET /health", "/health", status_is(200) + json_assert("$.status", "ok")),
        ("GET /market/symbols", "/api/v1/market/symbols", status_is(200) + json_assert("$.symbols")),
        ("GET /market/overview", "/api/v1/market/overview", status_is(200)),
        ("GET /market/orderbook/AAPL", "/api/v1/market/orderbook/AAPL", status_is(200) + json_assert("$.bids[0].price") + json_assert("$.asks[0].price")),
        ("GET /market/ticker/TSLA", "/api/v1/market/ticker/TSLA", status_is(200) + json_assert("$.last_price")),
        ("GET /market/history/AAPL (candles)", "/api/v1/market/history/AAPL", status_is(200)),
        ("GET /market/tape/MSFT (recent prints)", "/api/v1/market/tape/MSFT", status_is(200)),
        ("GET /market/orderbook/NOPE (unknown symbol)", "/api/v1/market/orderbook/NOPE", status_is(404)),
    ]
    children = "".join(sampler(n, "GET", p, None, a + max_duration(3000)) for n, p, a in gets) + think_time()  # ONE timer for the whole group
    return plan("NexusTrade - LT-03 Market-data read load",
                "Many concurrent viewers polling the public market-data endpoints (no login needed).",
                headers(("Accept", "application/json")) + children, "Market viewers", users="${__P(users,50)}", loops="${__P(loops,20)}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for fname, builder in (("LT-01_login_load.jmx", login_plan), ("LT-02_order_placement_load.jmx", trading_plan),
                           ("LT-03_market_data_read_load.jmx", market_plan)):
        (OUT / fname).write_text(builder(), encoding="utf-8")
        print("wrote", OUT / fname)
