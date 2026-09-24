# syntax=docker/dockerfile:1

# ---------- Étape 1 : build du JAR ----------
# Image officielle Eclipse Temurin (Adoptium) — JDK complet uniquement pour compiler.
# Temurin 21 LTS : seule variante Alpine publiée pour amd64 ET arm64 (Mac Apple Silicon) ;
# le bytecode reste en Java 17 (options.release = 17 dans build.gradle)
FROM eclipse-temurin:25-jdk-alpine AS build
WORKDIR /src

# 1) Wrapper + descripteurs de build d'abord : ce layer (dépendances) reste en cache
#    tant que build.gradle ne change pas
COPY gradlew settings.gradle build.gradle ./
COPY gradle ./gradle
RUN chmod +x gradlew && ./gradlew dependencies --no-daemon -q > /dev/null

# 2) Sources ensuite
COPY src ./src
ARG APP_VERSION=0.0.1-SNAPSHOT
# Les tests sont exécutés dans la CI (job "backend") : pas besoin de les rejouer ici
RUN ./gradlew bootJar --no-daemon -PappVersion=${APP_VERSION} \
    && cp build/libs/*.jar /src/app.jar

# ---------- Étape 2 : image d'exécution minimale ----------
# JRE seul (pas de compilateur) sur Alpine : surface d'attaque et taille réduites
FROM eclipse-temurin:25-jre-alpine AS runtime

LABEL org.opencontainers.image.title="orion-microcrm-back" \
      org.opencontainers.image.description="API REST Spring Boot de MicroCRM" \
      org.opencontainers.image.source="https://github.com/astriiiixxxx/projet9"

# Utilisateur non-root dédié (bonne pratique OWASP / CIS Docker Benchmark)
RUN addgroup -S app && adduser -S app -G app
WORKDIR /app
COPY --from=build --chown=app:app /src/app.jar /app/app.jar
USER app

EXPOSE 8080

# La JVM respecte les limites mémoire du conteneur
ENV JAVA_OPTS="-XX:MaxRAMPercentage=75.0"

HEALTHCHECK --interval=15s --timeout=3s --start-period=40s --retries=5 \
  CMD wget -qO- http://127.0.0.1:8080/ > /dev/null || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
