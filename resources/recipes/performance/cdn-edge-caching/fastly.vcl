backend F_origin {
  .host = "origin.example.com";
  .port = "443";
  .ssl = true;
  .connect_timeout = 1s;
  .first_byte_timeout = 15s;
  .between_bytes_timeout = 10s;
}

sub vcl_recv {
  #FASTLY recv
  set req.backend = F_origin;
  if (req.method != "GET" && req.method != "HEAD") {
    return(pass);
  }

  if (req.http.Authorization || req.http.Cookie ~ "(?:^|;\s*)(?:session|auth|logged_in)=") {
    return(pass);
  }

  return(lookup);
}

sub vcl_fetch {
  #FASTLY fetch
  if (beresp.http.Set-Cookie) {
    return(pass);
  }

  if (beresp.http.Cache-Control ~ "(?:private|no-cache|no-store)" || beresp.http.Surrogate-Control ~ "(?:private|no-cache|no-store)") {
    return(pass);
  }

  if (req.url.ext ~ "(?i)^(css|js|png|jpe?g|webp|avif|svg|woff2)\z" && beresp.status == 200) {
    set beresp.ttl = 31536000s;
    set beresp.ttl -= std.atoi(beresp.http.Age);
    set beresp.http.Cache-Control = "public, max-age=31536000, immutable";
    if (!beresp.http.Surrogate-Key) {
      set beresp.http.Surrogate-Key = "static";
    } else if (beresp.http.Surrogate-Key !~ "(?:^| )static(?: |\z)") {
      set beresp.http.Surrogate-Key = beresp.http.Surrogate-Key " static";
    }
    set beresp.stale_while_revalidate = 60s;
    set beresp.stale_if_error = 86400s;
  } else if (!beresp.http.Expires && !(beresp.http.Surrogate-Control ~ "max-age") && !(beresp.http.Cache-Control ~ "(?:s-maxage|max-age)")) {
    set beresp.ttl = 60s;
  }

  return(deliver);
}
