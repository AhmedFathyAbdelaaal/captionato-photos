#!/bin/sh
# Render the SPA's runtime config from container env vars (Coolify-injected),
# so API_BASE_URL / TURNSTILE_SITE_KEY drive the frontend without a rebuild.
set -e

: "${API_BASE_URL:=https://api.photos.captionato.tech}"
: "${TURNSTILE_SITE_KEY:=}"
# Where nginx itself reaches the API for link previews (/og/*). Defaults to the
# public URL; on a shared Docker network an internal one (http://backend:8000)
# skips the round trip through the proxy.
: "${API_INTERNAL_URL:=$API_BASE_URL}"

cat > /usr/share/nginx/html/assets/config.json <<EOF
{
  "apiBaseUrl": "${API_BASE_URL}",
  "turnstileSiteKey": "${TURNSTILE_SITE_KEY}"
}
EOF

# nginx needs a resolver to look up a proxy_pass host held in a variable; use
# the container's own DNS server (Docker's 127.0.0.11 on user networks).
if [ -z "${NGINX_RESOLVER:-}" ]; then
  NGINX_RESOLVER=$(awk '/^nameserver/ { print $2; exit }' /etc/resolv.conf)
  case "$NGINX_RESOLVER" in *:*) NGINX_RESOLVER="[$NGINX_RESOLVER]" ;; esac
fi
: "${NGINX_RESOLVER:=1.1.1.1}"

cat > /etc/nginx/captionato-runtime.conf <<EOF
resolver ${NGINX_RESOLVER} valid=300s ipv6=off;
set \$captionato_api "${API_INTERNAL_URL%/}";
EOF

echo "[captionato] runtime config: API=${API_BASE_URL} previews-via=${API_INTERNAL_URL} turnstile=${TURNSTILE_SITE_KEY:+on}"
