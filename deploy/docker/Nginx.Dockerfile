FROM nginx:1.31.3-alpine3.24@sha256:4a73073bd557c65b759505da037898b61f1be6cbcc3c2c3aeac22d2a470c1752

RUN rm -f /etc/nginx/conf.d/default.conf

USER 101:101
ENTRYPOINT ["/usr/sbin/nginx"]
CMD ["-g", "daemon off;", "-c", "/etc/nginx/nginx.conf"]
