# Service Messaging Metrics

Monitor message-based service communication including publishing, receiving, and processing of messages via queues and topics.

**Contents:**

- [Message Throughput](#message-throughput)
- [Message Processing Failures](#message-processing-failures)
- [Consumer Lag Analysis](#consumer-lag-analysis)
- [Combined Messaging Overview](#combined-messaging-overview)

**Key Metrics:**

| Metric Key | Description | Unit |
|------------|-------------|------|
| `dt.service.messaging.publish.count` | Messages sent to queues or topics | count |
| `dt.service.messaging.receive.count` | Messages received from queues or topics | count |
| `dt.service.messaging.process.count` | Messages processed, failed ones included | count |
| `dt.service.messaging.process.failure_count` | Messages that failed processing | count |
| `dt.service.messaging.process.duration` | Message processing time (histogram) | µs |

`process.count` already includes failed messages, so the processing failure rate is
`failure_count / process.count`.

**Combining messaging metrics:** by default a `timeseries` with several metrics only returns
rows where every metric has data for the same dimension values. Publishers and consumers are
different services, so publish and receive counts never share a `dt.service.name`, and
`process.failure_count` only has data once a message fails. Add `union: true` to keep every row
(missing metrics become `null`), and compare publish and receive counts per
`messaging.destination.name`.

### Message Throughput

#### Published Messages by Destination

```dql
timeseries published = sum(dt.service.messaging.publish.count),
  by: {dt.service.name, messaging.system, messaging.destination.name}
```

#### Received and Processed Messages by Consumer

```dql
timeseries {
  received = sum(dt.service.messaging.receive.count),
  processed = sum(dt.service.messaging.process.count)
}, by: {dt.service.name, messaging.system, messaging.destination.name}, union: true
```

#### Processing Failure Rate

```dql
timeseries {
    processed = sum(dt.service.messaging.process.count, scalar: true),
    failures = sum(dt.service.messaging.process.failure_count, scalar: true)
  }, by: {dt.service.name, messaging.destination.name}, union: true
| fieldsAdd failures = coalesce(failures, 0)
| fieldsAdd failure_rate_pct = (failures * 100.0) / processed
| sort failure_rate_pct desc
```

#### Processing Duration by Destination

```dql
timeseries {
  p50 = percentile(dt.service.messaging.process.duration, 50),
  p95 = percentile(dt.service.messaging.process.duration, 95)
}, by: {dt.service.name, messaging.system, messaging.destination.name}
| fieldsAdd p50_ms = p50[] / 1000, p95_ms = p95[] / 1000
```

### Message Processing Failures

`process.failure_count` has data only for services where processing failed. An empty result
means no failures in the timeframe.

#### Services with Highest Processing Failures

```dql
timeseries failures = sum(dt.service.messaging.process.failure_count), by: {dt.service.name}
| fieldsAdd total_failures = arraySum(failures)
| filter total_failures > 0
| sort total_failures desc
```

#### Processing Failure Spike Detection

```dql
timeseries failures = sum(dt.service.messaging.process.failure_count), by: {dt.service.name}
| fieldsAdd {
    max_failures = arrayMax(failures),
    avg_failures = arrayAvg(failures),
    spike_ratio = arrayMax(failures) / arrayAvg(failures)
  }
| filter spike_ratio > 3 and arraySum(failures) > 10
| sort spike_ratio desc
```

### Consumer Lag Analysis

How to compare published and received messages depends on how the destination delivers them:

- **Fan-out (topics):** each Kafka consumer group or pub/sub subscriber receives every message.
  Compare the messages published with what *each* consumer received.
- **Competing consumers (queues):** with SQS, RabbitMQ queues, and similar, each message goes to
  one consumer. Compare the messages published with the *sum* received over all consumers.

Several instances of the same consumer service are one row in both queries, so this only matters
when different services consume the same destination.

#### Published vs Received per Consumer (Topics)

```dql
timeseries received = sum(dt.service.messaging.receive.count, scalar: true),
  by: {dt.service.name, messaging.system, messaging.destination.name}
| join [
    timeseries published = sum(dt.service.messaging.publish.count, scalar: true),
      by: {messaging.system, messaging.destination.name}
  ], kind: leftOuter, on: {messaging.system, messaging.destination.name}, fields: {published}
| fieldsAdd receive_gap = published - received, receive_gap_pct = (published - received) * 100.0 / published
| sort receive_gap desc
```

#### Published vs Received per Destination (Queues)

```dql
timeseries {
    published = sum(dt.service.messaging.publish.count, scalar: true),
    received = sum(dt.service.messaging.receive.count, scalar: true)
  }, by: {messaging.system, messaging.destination.name}, union: true
| fieldsAdd received = coalesce(received, 0)
| fieldsAdd receive_gap = published - received, receive_gap_pct = (published - received) * 100.0 / published
| sort receive_gap desc
```

A gap that keeps growing over consecutive timeframes points to consumer lag. Small negative gaps
are normal: messages published before the timeframe are received inside it. Destinations that
trigger a function directly (for example SQS to AWS Lambda) have no receive count; the function
shows up as FaaS invocations with `faas.trigger == "pubsub"` (see [faas-metrics.md](faas-metrics.md)).

### Combined Messaging Overview

#### Full Messaging Pipeline Health per Destination

```dql
timeseries {
    published = sum(dt.service.messaging.publish.count, scalar: true),
    received = sum(dt.service.messaging.receive.count, scalar: true),
    processed = sum(dt.service.messaging.process.count, scalar: true),
    failures = sum(dt.service.messaging.process.failure_count, scalar: true)
  }, by: {messaging.system, messaging.destination.name}, union: true
| fieldsAdd failures = coalesce(failures, 0)
| fieldsAdd failure_rate_pct = if(processed > 0, (failures * 100.0) / processed, else: 0)
| sort failures desc
```

`received` and `processed` sum over all consumers, so with several consumers they exceed
`published`.

---

**← Back to**: [Application Services Skill](../SKILL.md) · [Service Metrics Catalog](service-metrics-catalog.md)
