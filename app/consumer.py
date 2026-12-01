import json
import os
from pathlib import Path
from confluent_kafka import Consumer, KafkaError
from app.main import run_triage_pipeline
from app.schemas.incident import RawAlertPayload


def run_consumer() -> None:
    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    topic = os.getenv("KAFKA_ALERTS_TOPIC", "incident.alerts")
    group_id = os.getenv("KAFKA_GROUP_ID", "opsguard-triage-group")
    audit_path = Path(os.getenv("AUDIT_LOG_PATH", "data/audit_log.jsonl"))

    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
        }
    )
    consumer.subscribe([topic])

    try:
        while True:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    print(f"Kafka consumer error: {msg.error()}")
                continue

            raw_dict = json.loads(msg.value().decode("utf-8"))
            alert = RawAlertPayload.model_validate(raw_dict)
            result = run_triage_pipeline(alert)
            print(f"Triaged {result.incident_id} -> {result.matched_runbook} (audit: {audit_path})")
    finally:
        consumer.close()


if __name__ == "__main__":
    run_consumer()
