FROM eclipse-temurin:21-jdk-alpine
WORKDIR /app
COPY Server.java client.html ./
RUN javac Server.java
EXPOSE 8000
CMD ["java", "Server"]
