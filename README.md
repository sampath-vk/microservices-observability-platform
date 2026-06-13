# Microservices Observability Platform

The project wires together a simple order-processing flow across several Python services, then layers on the three pillars of observability: **logs**, **metrics**, and **traces**. The goal is to make it easy to follow a single customer request from the API gateway through payment processing, into Kafka events, and back out through a consumer, all from one Grafana dashboard.

---

## What this project set out to do

- Where did this request go, and how long did each step take?
- Why did this payment fail ?
- Is Kafka keeping up, or is a consumer falling behind?
- Can I jump from a slow trace straight into the relevant logs and metrics?

Each piece of the stack was added incrementally 
structured logging -> metrics -> tracing 

---

## The application

A minimal e-commerce flow, split across four services:

| Service | Role |
|---------|------|
| **Gateway** | Public entry point — accepts `POST /orders` and forwards to the order service |
| **Order service** | Creates an order, publishes an `orders.created` event, then calls payment |
| **Payment service** | Simulates payment processing (random latency and ~20% failure rate), publishes `payments.completed` or `payments.failed` events |
| **Event consumer** | Listens to all Kafka topics and logs every event it receives |


Kafka sits behind the order and payment services as the event backbone.

---

## What was built 

### 1. Centralized logging

Every service emits **structured JSON logs** (via `structlog`) with timestamps, service names, request IDs, and — once tracing is enabled — trace and span IDs baked in.

**Fluent Bit** tails container logs, parses the JSON, and ships everything to **Loki**. **Grafana** is pre-provisioned with Loki as a datasource, so you can search logs by service, request ID, or trace ID without leaving the UI.

### 2. Metrics and distributed tracing

Each HTTP service exposes a `/metrics` endpoint scraped by **Prometheus**. Request counts, latencies, and status codes are collected automatically through FastAPI instrumentation.

**OpenTelemetry** tracing is wired into every service. Spans are exported through an **OTEL Collector** into **Grafana Tempo**. In Grafana, Tempo is linked to both Loki and Prometheus — so from a trace you can pivot to the logs and request-rate charts for that same moment in time.

### 3. Kafka observability

- Custom Prometheus counters for messages produced and consumed per topic
- **kafka-exporter** for broker and consumer-group metrics
- **Alert rules** for broker downtime, high consumer lag, and stale consumer groups
- A **Kafka overview dashboard** in Grafana to watch throughput and lag at a glance

Trace context is propagated through Kafka message headers, so consuming an event continues the same trace that produced it.

---


## Getting started

**Prerequisites:** Docker and Docker Compose.

```bash
docker compose up --build
```

Once everything is healthy, these are the main entry points:

| What | URL |
|------|-----|
| API (create an order) | http://localhost:8000 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

### Try it out

Place a test order:

```bash
curl -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -d '{"product_name": "widget", "amount": 9.99}'
```

### Where to look in Grafana

Open Grafana at http://localhost:3000 and explore:

- **Explore → Loki** — filter by `service`, `request_id`, or `trace_id`
- **Explore → Tempo** — search traces by service name; use *Trace to logs* and *Trace to metrics* to connect the dots
- **Dashboards → Kafka overview** — broker health, consumer lag, and message flow

---

## Project layout

```
services/
├── gateway/            # API entry point
├── order-service/    # Order creation + Kafka producer
├── payment-service/  # Payment simulation + Kafka producer
├── event-consumer/   # Kafka consumer
└── shared/kafka/     # Shared Kafka client, metrics, and trace propagation

infra/
├── fluent-bit/       # Log collection config
├── loki/             # Log storage config
├── prometheus/       # Scrape targets and Kafka alert rules
├── tempo/            # Trace backend + OTEL collector config
└── grafana/          # Datasources, dashboards, and provisioning
```

---

