FROM eclipse-temurin:21-jdk-alpine
WORKDIR /app
COPY CanonicalServer.java Server.java client.html ./
RUN javac CanonicalServer.java Server.java
EXPOSE 8000
CMD ["java", "Server"]
