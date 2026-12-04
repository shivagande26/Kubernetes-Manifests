package com.log.logdemo.logapp;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

import java.util.UUID;

@SpringBootApplication
public class LogappApplication {

    private static final Logger log =
            LoggerFactory.getLogger(LogappApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(LogappApplication.class, args);
    }

    @Bean
    CommandLineRunner startupLogger() {
        return args -> {
            MDC.put("request_id", UUID.randomUUID().toString());

            try {
                log.info("Application started");
                log.warn("This is a warning example");

                try {
                    throw new IllegalStateException("Example startup exception");
                } catch (Exception exception) {
                    log.error("Example error occurred", exception);
                }
            } finally {
                MDC.clear();
            }
        };
    }
}