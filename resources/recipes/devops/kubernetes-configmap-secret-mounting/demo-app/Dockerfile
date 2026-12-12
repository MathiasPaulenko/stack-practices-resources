FROM busybox:1.36
COPY baked/ /etc/app/
COPY start.sh /start.sh
RUN chmod +x /start.sh
CMD ["/start.sh"]
