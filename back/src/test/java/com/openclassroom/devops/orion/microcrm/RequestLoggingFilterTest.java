package com.openclassroom.devops.orion.microcrm;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import jakarta.servlet.ServletException;

@ExtendWith(OutputCaptureExtension.class)
class RequestLoggingFilterTest {

    private final RequestLoggingFilter filter = new RequestLoggingFilter();

    @Test
    void logsSuccessfulRequestAtInfoLevel(CapturedOutput output) throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/persons");
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain();

        filter.doFilter(request, response, chain);

        assertThat(chain.getRequest()).isSameAs(request);
        assertThat(output).contains("INFO").contains("http_request")
                .contains("http_method=GET").contains("http_path=/persons").contains("http_status=200");
    }

    @Test
    void logsClientErrorAtWarnLevel(CapturedOutput output) throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/persons/9999");
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain(new jakarta.servlet.http.HttpServlet() {
            @Override
            protected void service(jakarta.servlet.http.HttpServletRequest req,
                    jakarta.servlet.http.HttpServletResponse res) {
                res.setStatus(404);
            }
        });

        filter.doFilter(request, response, chain);

        assertThat(output).contains("WARN").contains("http_status=404");
    }

    @Test
    void logsUnhandledExceptionAsServerError(CapturedOutput output) {
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/persons");
        MockHttpServletResponse response = new MockHttpServletResponse();
        MockFilterChain chain = new MockFilterChain(new jakarta.servlet.http.HttpServlet() {
            @Override
            protected void service(jakarta.servlet.http.HttpServletRequest req,
                    jakarta.servlet.http.HttpServletResponse res) throws ServletException {
                throw new ServletException("boom");
            }
        });

        assertThrows(ServletException.class, () -> filter.doFilter(request, response, chain));
        assertThat(output).contains("ERROR").contains("http_status=500");
    }
}
