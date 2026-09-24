package com.openclassroom.devops.orion.microcrm;

import static net.logstash.logback.argument.StructuredArguments.kv;

import java.io.IOException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

/**
 * Journalise chaque requête HTTP avec des champs structurés (méthode, chemin, statut, durée).
 * Ces champs alimentent les tableaux de bord Kibana : volume, erreurs, temps de réponse.
 * Le niveau dépend du statut : 5xx = ERROR, 4xx = WARN, sinon INFO.
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestLoggingFilter extends OncePerRequestFilter {

    private static final Logger LOG = LoggerFactory.getLogger(RequestLoggingFilter.class);

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        long start = System.nanoTime();
        int status = HttpServletResponse.SC_INTERNAL_SERVER_ERROR;
        try {
            chain.doFilter(request, response);
            status = response.getStatus();
        } finally {
            long durationMs = (System.nanoTime() - start) / 1_000_000;
            Object[] fields = {
                    kv("http_method", request.getMethod()),
                    kv("http_path", request.getRequestURI()),
                    kv("http_status", status),
                    kv("duration_ms", durationMs),
                    kv("user_agent", request.getHeader("User-Agent"))
            };
            if (status >= 500) {
                LOG.error("http_request {} {} {} {} {}", fields);
            } else if (status >= 400) {
                LOG.warn("http_request {} {} {} {} {}", fields);
            } else {
                LOG.info("http_request {} {} {} {} {}", fields);
            }
        }
    }
}
