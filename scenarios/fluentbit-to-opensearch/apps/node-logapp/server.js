const express = require("express");
const crypto = require("crypto");
const pino = require("pino");

const app = express();

const PORT = Number(process.env.PORT || 8080);

const SERVICE_NAME =
  process.env.SERVICE_NAME || "user-management-app";

const APP_ENVIRONMENT =
  process.env.APP_ENVIRONMENT || "development";

const LOG_LEVEL =
  process.env.LOG_LEVEL || "info";

/*
 * Configure Pino to produce fields compatible with
 * the Spring Boot application.
 */
const logger = pino({
  level: LOG_LEVEL,

  base: {
    service: SERVICE_NAME,
    environment: APP_ENVIRONMENT
  },

  // Convert numeric Pino levels into strings:
  // 30 -> INFO, 40 -> WARN, 50 -> ERROR
  formatters: {
    level(label) {
      return {
        level: label.toUpperCase()
      };
    }
  },

  // Use "timestamp" instead of Pino's default "time".
  timestamp: () => {
    return `,"timestamp":"${new Date().toISOString()}"`;
  }
});

app.use(express.json());

/*
 * Create or propagate a request ID.
 */
app.use((req, res, next) => {
  const requestId =
    req.header("X-Request-ID") || crypto.randomUUID();

  req.requestId = requestId;
  res.setHeader("X-Request-ID", requestId);

  next();
});

/*
 * Health endpoint.
 */
app.get("/health", (req, res) => {
  logger.info(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path
    },
    "Health check succeeded"
  );

  res.status(200).send("UP");
});

/*
 * Hello endpoint.
 */
app.get("/hello", (req, res) => {
  logger.info(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path
    },
    "Hello endpoint called"
  );

  res.status(200).json({
    message: "Hello from Node.js",
    request_id: req.requestId
  });
});

/*
 * Warning endpoint.
 */
app.get("/warning", (req, res) => {
  logger.warn(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path
    },
    "Warning endpoint called"
  );

  res.status(200).send("Warning log generated");
});

/*
 * Do not use /error because Spring Boot and some frameworks
 * reserve that path for internal error handling.
 */
app.get("/generate-error", (req, res) => {
  const error = new Error("Example database connection failure");

  logger.error(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path,
      exception: error.stack
    },
    "Database operation failed"
  );

  res.status(500).send("Error log generated");
});

/*
 * Handle unknown routes without a Whitelabel-style HTML page.
 */
app.use((req, res) => {
  logger.warn(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path,
      http_status: 404
    },
    "Route not found"
  );

  res.status(404).json({
    message: "Route not found",
    request_id: req.requestId
  });
});

/*
 * Handle unexpected application errors.
 */
app.use((error, req, res, next) => {
  logger.error(
    {
      request_id: req.requestId,
      http_method: req.method,
      http_path: req.path,
      exception: error.stack
    },
    "Unhandled application error"
  );

  res.status(500).json({
    message: "Internal server error",
    request_id: req.requestId
  });
});

const server = app.listen(PORT, "0.0.0.0", () => {
  logger.info(
    {
      port: PORT
    },
    "Application started successfully"
  );
});

/*
 * Graceful shutdown.
 */
function shutdown(signal) {
  logger.info(
    {
      signal
    },
    "Application shutting down"
  );

  server.close(() => {
    process.exit(0);
  });
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));