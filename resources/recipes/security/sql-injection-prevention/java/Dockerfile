FROM maven:3.9.11-eclipse-temurin-21 AS build

WORKDIR /app
COPY java/pom.xml ./pom.xml
RUN mvn -q -DskipTests dependency:go-offline

COPY java/src ./src
RUN mvn -q -DskipTests package dependency:copy-dependencies

FROM eclipse-temurin:21-jdk

WORKDIR /app
COPY --from=build /app/target/classes ./classes
COPY --from=build /app/target/dependency ./dependency

CMD ["java", "-Dorg.jooq.no-logo=true", "-Dorg.jooq.no-tips=true", "-cp", "classes:dependency/*", "SqlInjectionHarness"]
