-- Materialize Kafka Connection
--
-- This script creates the connection to Redpanda (Kafka) and defines
-- sources for all Agency OS event topics.

-- Drop existing connection if exists
DROP CONNECTION IF EXISTS kafka_connection CASCADE;

-- Create Kafka connection
CREATE CONNECTION kafka_connection TO KAFKA (
    BROKER 'redpanda:9092',
    SECURITY PROTOCOL PLAINTEXT
);

-- Verify connection
SELECT mz_internal.mz_show_kafka_broker_details('kafka_connection');
