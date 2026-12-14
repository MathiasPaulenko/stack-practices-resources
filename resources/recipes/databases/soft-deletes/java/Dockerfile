FROM maven:3.9.11-eclipse-temurin-21

WORKDIR /app
COPY pom.xml .
RUN mvn -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -q -DskipTests package

CMD ["java", "-jar", "target/soft-delete-lab-1.0.0-jar-with-dependencies.jar"]
