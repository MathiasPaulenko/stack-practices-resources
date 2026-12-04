"""RabbitMQ 4.x clustering and high availability setup.

Shows quorum queue declaration with poison message handling (x-delivery-limit),
a dead-lettered queue, and a classic priority queue. Classic queue mirroring
was removed in RabbitMQ 4.0 - quorum queues and streams are the only
replicated options.
Run: python python_clustering.py
"""
import pika


def declare_quorum_queue(channel, queue_name="orders"):
    """Declare a quorum queue with Raft consensus replication.

    x-delivery-limit caps redeliveries of the same message: once the broker's
    x-delivery-count reaches the limit it dead-letters or drops the message.
    Default is 20 since RabbitMQ 4.0; set it explicitly to make intent clear.
    """
    channel.queue_declare(
        queue=queue_name,
        durable=True,
        arguments={"x-queue-type": "quorum", "x-delivery-limit": 10},
    )
    print(f"Quorum queue '{queue_name}' declared (delivery-limit: 10)")


def declare_dlx_queue(channel, queue_name="orders_with_dlx"):
    """Declare a queue with dead letter exchange and TTL."""
    channel.exchange_declare(exchange=f"{queue_name}_dlx", exchange_type="direct")
    channel.queue_declare(queue=f"{queue_name}_dead_letter")
    channel.queue_bind(
        exchange=f"{queue_name}_dlx",
        queue=f"{queue_name}_dead_letter",
        routing_key=queue_name,
    )

    args = {
        "x-dead-letter-exchange": f"{queue_name}_dlx",
        "x-dead-letter-routing-key": queue_name,
        "x-message-ttl": 60000,
    }
    channel.queue_declare(queue=queue_name, arguments=args)
    print(f"Queue '{queue_name}' declared with DLX and 60s TTL")


def declare_priority_queue(channel, queue_name="priority_orders", max_priority=10):
    """Declare a classic priority queue.

    Fine-grained x-max-priority is a classic queue feature; quorum queues only
    offer coarse priority levels. Declared explicitly as classic so it works
    even when the vhost default queue type is quorum.
    """
    channel.queue_declare(
        queue=queue_name,
        arguments={"x-queue-type": "classic", "x-max-priority": max_priority},
    )
    print(f"Priority queue '{queue_name}' declared (classic, max priority: {max_priority})")


# Cluster management commands (run via bash, not Python):
# rabbitmqctl stop_app
# rabbitmqctl join_cluster rabbit@rabbit1
# rabbitmqctl start_app
# rabbitmqctl cluster_status

if __name__ == "__main__":
    connection = pika.BlockingConnection(pika.ConnectionParameters("localhost"))
    channel = connection.channel()
    declare_quorum_queue(channel)
    declare_dlx_queue(channel)
    declare_priority_queue(channel)
    connection.close()
