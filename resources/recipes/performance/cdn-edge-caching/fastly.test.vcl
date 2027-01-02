// @scope: recv
// @suite: non-idempotent methods bypass the cache
sub test_post_passes {
  set req.method = "POST";
  testing.call_subroutine("vcl_recv");
  assert.state(pass);
}

// @scope: recv
// @suite: session cookies bypass the cache
sub test_session_cookie_passes {
  set req.method = "GET";
  set req.http.Cookie = "cart=1; session=abc123";
  testing.call_subroutine("vcl_recv");
  assert.state(pass);
}

// @scope: recv
// @suite: anonymous GET requests can use the cache
sub test_anonymous_get_lookups {
  set req.method = "GET";
  unset req.http.Cookie;
  unset req.http.Authorization;
  testing.call_subroutine("vcl_recv");
  assert.state(lookup);
}

// @scope: fetch
// @suite: immutable static assets receive one-year TTL and purge key
sub test_static_asset_is_cached {
  set req.url = "/assets/app.v1.js";
  set beresp.status = 200;
  testing.call_subroutine("vcl_fetch");
  assert.state(deliver);
  assert.equal(beresp.ttl, 31536000s);
  assert.equal(beresp.http.Cache-Control, "public, max-age=31536000, immutable");
  assert.equal(beresp.http.Surrogate-Key, "static");
  assert.equal(beresp.stale_while_revalidate, 60s);
  assert.equal(beresp.stale_if_error, 86400s);
}

// @scope: fetch
// @suite: upstream Age is subtracted from an explicit asset TTL
sub test_static_asset_ttl_accounts_for_upstream_age {
  set req.url = "/assets/app.v1.js";
  set beresp.status = 200;
  set beresp.http.Age = "120";
  testing.call_subroutine("vcl_fetch");
  assert.equal(beresp.ttl, 31535880s);
}

// @scope: fetch
// @suite: existing surrogate keys are preserved without duplication
sub test_surrogate_key_is_appended_once {
  set req.url = "/assets/app.v1.js";
  set beresp.status = 200;
  set beresp.http.Surrogate-Key = "deploy-42 static";
  testing.call_subroutine("vcl_fetch");
  assert.equal(beresp.http.Surrogate-Key, "deploy-42 static");
}

// @scope: fetch
// @suite: Set-Cookie responses are never stored
sub test_set_cookie_passes {
  set req.url = "/assets/app.v1.js";
  set beresp.status = 200;
  set beresp.http.Set-Cookie = "session=abc; Path=/";
  testing.call_subroutine("vcl_fetch");
  assert.state(pass);
}

// @scope: fetch
// @suite: private cache-control responses are never stored
sub test_private_cache_control_passes {
  set req.url = "/account/profile.js";
  set beresp.status = 200;
  set beresp.http.Cache-Control = "private, max-age=300";
  testing.call_subroutine("vcl_fetch");
  assert.state(pass);
}

// @scope: fetch
// @suite: responses without freshness headers receive a short fallback TTL
sub test_html_fallback_ttl {
  set req.url = "/";
  set beresp.status = 200;
  unset beresp.http.Cache-Control;
  unset beresp.http.Surrogate-Control;
  unset beresp.http.Expires;
  unset beresp.http.Set-Cookie;
  testing.call_subroutine("vcl_fetch");
  assert.state(deliver);
  assert.equal(beresp.ttl, 60s);
}
