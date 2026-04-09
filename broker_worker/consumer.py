import json
import os
import pika

from db_writer import save_batch

RABBITMQ_HOST = os.getenv('RABBITMQ_HOST', 'localhost')
RABBITMQ_PORT = int(os.getenv('RABBITMQ_PORT', '5672'))
RABBITMQ_USER = os.getenv('RABBITMQ_USER', 'guest')
RABBITMQ_PASSWORD = os.getenv('RABBITMQ_PASSWORD', 'guest')

RABBITMQ_EXCHANGE = os.getenv('RABBITMQ_EXCHANGE', 'bite_metrics_exchange')
RABBITMQ_EXCHANGE_TYPE = os.getenv('RABBITMQ_EXCHANGE_TYPE', 'topic')
RABBITMQ_QUEUE = os.getenv('RABBITMQ_QUEUE', 'bite_metrics_queue')
RABBITMQ_BINDING_KEY = os.getenv('RABBITMQ_BINDING_KEY', 'metrics.#')


def callback(ch, method, properties, body):
    try:
        data = json.loads(body)
        save_batch(data)
        print(f"Mensaje procesado correctamente. job_id={data.get('job_id')}")
        ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as e:
        print(f"Error procesando mensaje: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def main():
    credentials = pika.PlainCredentials(
        RABBITMQ_USER,
        RABBITMQ_PASSWORD
    )

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=RABBITMQ_HOST,
            port=RABBITMQ_PORT,
            credentials=credentials
        )
    )

    channel = connection.channel()

    channel.exchange_declare(
        exchange=RABBITMQ_EXCHANGE,
        exchange_type=RABBITMQ_EXCHANGE_TYPE,
        durable=True
    )

    channel.queue_declare(
        queue=RABBITMQ_QUEUE,
        durable=True
    )

    channel.queue_bind(
        exchange=RABBITMQ_EXCHANGE,
        queue=RABBITMQ_QUEUE,
        routing_key=RABBITMQ_BINDING_KEY
    )

    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(
        queue=RABBITMQ_QUEUE,
        on_message_callback=callback
    )

    print("Esperando mensajes...")
    channel.start_consuming()


if __name__ == "__main__":
    main()
