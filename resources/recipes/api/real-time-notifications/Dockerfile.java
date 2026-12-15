FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml ./
RUN mvn -q -DskipTests dependency:go-offline
COPY src/main/java/com/stackpractices/notifications/NotificationContract.java src/main/java/com/stackpractices/notifications/NotificationServer.java ./src/main/java/com/stackpractices/notifications/
COPY client.html ./src/main/resources/static/index.html
COPY client-core.mjs ./src/main/resources/static/client-core.mjs
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
RUN addgroup -S app && adduser -S app -G app
COPY --from=build /build/target/real-time-notifications-1.0.0.jar /app/app.jar
USER app
EXPOSE 8000
CMD ["java", "-jar", "/app/app.jar"]
