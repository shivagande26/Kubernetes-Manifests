package com.log.logdemo.logapp;

import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {

    private static final Logger log =
            LoggerFactory.getLogger(DemoController.class);

    @GetMapping("/health")
    public ResponseEntity<String> health() {
        String requestId = UUID.randomUUID().toString();
        MDC.put("request_id", requestId);

        try {
            log.info("Health check succeeded");
            return ResponseEntity.ok("UP");
        } finally {
            MDC.clear();
        }
    }

    @GetMapping("/hello")
    public ResponseEntity<String> hello() {
        String requestId = UUID.randomUUID().toString();
        MDC.put("request_id", requestId);

        try {
            log.info("Hello endpoint called");

            return ResponseEntity.ok(
                    "Hello from Spring Boot. Request ID: " + requestId
            );
        } finally {
            MDC.clear();
        }
    }

    @GetMapping("/warning")
    public ResponseEntity<String> warning() {
        String requestId = UUID.randomUUID().toString();
        MDC.put("request_id", requestId);

        try {
            log.warn("Warning endpoint called");
            return ResponseEntity.ok("Warning log generated");
        } finally {
            MDC.clear();
        }
    }

    @GetMapping("/generate-error")
    public ResponseEntity<String> generateError() {
        String requestId = UUID.randomUUID().toString();
        MDC.put("request_id", requestId);

        try {
            try {
                throw new IllegalStateException(
                        "Example database connection failure"
                );
            } catch (Exception exception) {
                log.error("Database operation failed", exception);
            }

            return ResponseEntity
                    .status(HttpStatus.INTERNAL_SERVER_ERROR)
                    .body("Error log generated");

        } finally {
            MDC.clear();
        }
    }
}