package com.openclassroom.devops.orion.microcrm;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.rest.core.config.RepositoryRestConfiguration;
import org.springframework.data.rest.webmvc.config.RepositoryRestConfigurer;
import org.springframework.web.servlet.config.annotation.CorsRegistry;

/**
 * Configuration Spring Data REST.
 * CORS : seules les origines listées dans microcrm.cors.allowed-origins peuvent appeler l'API
 * (auparavant "*", signalé par SonarQube java:S5122 / OWASP A02:2025).
 */
@Configuration
public class SpringDataRestCustomization implements RepositoryRestConfigurer {

    private final String[] allowedOrigins;

    public SpringDataRestCustomization(@Value("${microcrm.cors.allowed-origins}") String[] allowedOrigins) {
        this.allowedOrigins = allowedOrigins;
    }

    @Override
    public void configureRepositoryRestConfiguration(RepositoryRestConfiguration config, CorsRegistry cors) {
        config.exposeIdsFor(Person.class, Organization.class);
        cors.addMapping("/**")
                .allowedOrigins(allowedOrigins)
                .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
                .allowCredentials(false)
                .maxAge(3600);
    }
}
