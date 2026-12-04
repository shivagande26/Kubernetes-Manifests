import base64
import json
import re
from datetime import datetime, timezone


# Supports records where CRI was not fully parsed.
CRI_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+"
    r"(?P<stream>stdout|stderr)\s+"
    r"(?P<logtag>\S+)\s+"
    r"(?P<message>.*)$",
    re.DOTALL
)

# Supports:
# [INFO] message
# INFO message
# ERROR: message
# WARN - message
LEVEL_PATTERN = re.compile(
    r"^\s*(?:"
    r"\[(?P<bracket_level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL)\]"
    r"|(?P<plain_level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL)"
    r")\s*[-:]?\s*(?P<message>.*)$",
    re.IGNORECASE | re.DOTALL
)


# Only retain approved application fields.
# This avoids uncontrolled field growth in OpenSearch.
ALLOWED_APPLICATION_FIELDS = {
    "service",
    "logger",
    "request_id",
    "trace_id",
    "span_id",
    "http_method",
    "http_path",
    "http_status",
    "duration_ms",
    "exception",
    "error",
    "user_id"
}


def parse_json(value):
    """
    Parse a JSON object from a string.
    Returns {} when the value is not a JSON object.
    """
    if not isinstance(value, str):
        return {}

    value = value.strip()

    if not value:
        return {}

    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def normalize_level(value):
    """
    Supports Java/Python string levels and Pino numeric levels.
    """

    if value is None:
        return None

    # Pino levels:
    # 10 trace, 20 debug, 30 info, 40 warn, 50 error, 60 fatal
    if isinstance(value, int):
        return {
            10: "TRACE",
            20: "DEBUG",
            30: "INFO",
            40: "WARN",
            50: "ERROR",
            60: "FATAL"
        }.get(value, "INFO")

    value = str(value).strip().upper()

    if value == "WARNING":
        return "WARN"

    return value


def normalize_timestamp(value):
    """
    Supports:
    - ISO-8601 strings
    - Epoch milliseconds used by Node.js/Pino
    - Epoch seconds
    """

    if value is None:
        return None

    if isinstance(value, (int, float)):
        # Node.js/Pino normally uses epoch milliseconds.
        if value > 10_000_000_000:
            timestamp = value / 1000
        else:
            timestamp = value

        return datetime.fromtimestamp(
            timestamp,
            tz=timezone.utc
        ).isoformat().replace("+00:00", "Z")

    return str(value)


def parse_cri_if_required(raw_record):
    """
    Fluent Bit with Parser cri normally produces:

    {
      "time": "...",
      "stream": "stdout",
      "logtag": "F",
      "log": "application message"
    }

    This function also supports records where the CRI prefix is
    still present inside the log field.
    """

    raw_log = raw_record.get("log", "")

    timestamp = raw_record.get("time")
    stream = raw_record.get("stream")
    message = raw_log

    if isinstance(raw_log, str):
        match = CRI_PATTERN.match(raw_log)

        if match:
            timestamp = timestamp or match.group("timestamp")
            stream = stream or match.group("stream")
            message = match.group("message")

    return timestamp, stream, message


def get_application_data(raw_record):
    """
    Supports these Fluent Bit shapes:

    1. Application JSON merged at top level:

       {
         "level": "INFO",
         "message": "Started"
       }

    2. Application JSON under log_processed:

       {
         "log_processed": {
           "level": "INFO",
           "message": "Started"
         }
       }

    3. JSON still present as a string in log:

       {
         "log": "{\"level\":\"INFO\",\"message\":\"Started\"}"
       }
    """

    application = {}

    # Case 1: Merge_Log_Key log_processed
    log_processed = raw_record.get("log_processed")

    if isinstance(log_processed, dict):
        application.update(log_processed)

    # Case 2: fields merged at top level by Fluent Bit
    top_level_fields = [
        "timestamp",
        "time",
        "level",
        "severity",
        "log_level",
        "message",
        "msg",
        "service",
        "logger",
        "request_id",
        "trace_id",
        "span_id",
        "http_method",
        "http_path",
        "http_status",
        "duration_ms",
        "exception",
        "error",
        "user_id"
    ]

    for field in top_level_fields:
        if field in raw_record:
            application.setdefault(field, raw_record[field])

    # Case 3: JSON inside the raw log field
    _, _, message = parse_cri_if_required(raw_record)

    if isinstance(message, str):
        parsed_message = parse_json(message)

        for key, value in parsed_message.items():
            application.setdefault(key, value)

    return application


def parse_plain_text_level(message):
    """
    Fallback for non-JSON logs.
    """

    if not isinstance(message, str):
        return None, message

    match = LEVEL_PATTERN.match(message)

    if not match:
        return None, message

    level = (
            match.group("bracket_level")
            or match.group("plain_level")
    )

    return normalize_level(level), match.group("message")


def remove_null_values(value):
    """
    Remove None values recursively from dictionaries.
    """

    if isinstance(value, dict):
        return {
            key: remove_null_values(item)
            for key, item in value.items()
            if item is not None
        }

    if isinstance(value, list):
        return [
            remove_null_values(item)
            for item in value
            if item is not None
        ]

    return value


def transform_log(raw_record):
    kubernetes = raw_record.get("kubernetes", {})
    labels = kubernetes.get("labels", {})

    if not isinstance(kubernetes, dict):
        kubernetes = {}

    if not isinstance(labels, dict):
        labels = {}

    application = get_application_data(raw_record)

    cri_timestamp, stream, raw_message = parse_cri_if_required(
        raw_record
    )

    # Kubernetes labels are authoritative.
    app_name = (
            labels.get("app.kubernetes.io/name")
            or labels.get("app")
            or kubernetes.get("container_name")
            or "unknown"
    )

    environment = (
            labels.get("environment")
            or labels.get("app.kubernetes.io/environment")
            or "unknown"
    )

    # Prefer application timestamp, then CRI timestamp.
    timestamp = (
            application.get("timestamp")
            or application.get("time")
            or cri_timestamp
            or datetime.now(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
    )

    timestamp = normalize_timestamp(timestamp)

    # Prefer structured application level.
    level = normalize_level(
        application.get("level")
        or application.get("severity")
        or application.get("log_level")
    )

    # Prefer structured application message.
    message = (
            application.get("message")
            or application.get("msg")
    )

    # Fallback for plain-text logs.
    if not message:
        fallback_level, fallback_message = parse_plain_text_level(
            raw_message
        )

        message = fallback_message

        if not level:
            level = fallback_level

    if not message:
        message = raw_message or ""

    # Application-provided service is retained, but app/environment
    # are derived from Kubernetes labels.
    service = application.get("service")

    # Build the normalized output.
    result = {
        "@timestamp": timestamp,
        "app": app_name,
        "environment": environment,
        "service": service,
        "level": level,
        "message": message,
        "stream": stream,

        "kubernetes": {
            "namespace": kubernetes.get("namespace_name"),
            "pod": kubernetes.get("pod_name"),
            "container": kubernetes.get("container_name"),
            "node": kubernetes.get("host")
        }
    }

    # Retain selected application fields.
    for field in ALLOWED_APPLICATION_FIELDS:
        if field in application:
            result[field] = application[field]

    # Retain only stable, useful Kubernetes labels.
    selected_labels = {}

    allowed_labels = {
        "app.kubernetes.io/name",
        "app.kubernetes.io/instance",
        "app.kubernetes.io/version",
        "app.kubernetes.io/component",
        "app.kubernetes.io/part-of",
        "environment"
    }

    for key, value in labels.items():
        if key in allowed_labels:
            selected_labels[key] = value

    result["kubernetes"]["labels"] = selected_labels

    return remove_null_values(result)


def lambda_handler(event, context):
    output_records = []

    for record in event.get("records", []):
        record_id = record["recordId"]

        try:
            decoded_data = base64.b64decode(
                record["data"]
            )

            raw_text = decoded_data.decode("utf-8").strip()

            if not raw_text:
                output_records.append({
                    "recordId": record_id,
                    "result": "Dropped",
                    "data": record["data"]
                })
                continue

            raw_record = json.loads(raw_text)

            normalized_record = transform_log(raw_record)

            # Firehose/OpenSearch expects newline-delimited JSON.
            output_text = (
                    json.dumps(
                        normalized_record,
                        ensure_ascii=False,
                        separators=(",", ":")
                    )
                    + "\n"
            )

            encoded_data = base64.b64encode(
                output_text.encode("utf-8")
            ).decode("utf-8")

            output_records.append({
                "recordId": record_id,
                "result": "Ok",
                "data": encoded_data
            })

        except Exception as error:
            print(
                f"Failed to transform record "
                f"{record_id}: {repr(error)}"
            )

            # Do not silently lose records. Firehose can route
            # ProcessingFailed records to its error handling path.
            output_records.append({
                "recordId": record_id,
                "result": "ProcessingFailed",
                "data": record["data"]
            })

    return {
        "records": output_records
    }