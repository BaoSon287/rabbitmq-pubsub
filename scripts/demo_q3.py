from scripts.lab import SERVICES, STUDENT, main, require
from common import EXCHANGE, bind, connect
from publisher import new_event, publish


def experiment(lab):
    # Đối chứng trước khi tạo tuition_queue. Chỉ email_queue tồn tại.
    with connect() as connection:
        channel = connection.channel()
        bind(channel, EXCHANGE, ["email_queue"])
        channel.confirm_delivery()
        event = new_event(STUDENT, "TEST-LATE", 1)
        publish(channel, EXCHANGE, event)
        method, props, body = channel.basic_get("email_queue", auto_ack=False)
        require(method and props.message_id == event["event_id"] and props.delivery_mode == 2,
                "Email không nhận được tin đối chứng persistent")
        channel.basic_ack(method.delivery_tag)
        bind(channel, EXCHANGE, ["tuition_queue"])
        ready = channel.queue_declare(queue="tuition_queue", passive=True).method.message_count
        lab.write(f"Đối chứng {props.message_id} | email_queue nhận 1 | tuition_queue bind sau, Ready={ready}")
        require(ready == 0, "Hàng đợi mới nhận tin cũ")

    for name in SERVICES:
        lab.start(name)
    lab.stop("tuition")
    ids = lab.send("five", STUDENT)
    lab.verify(ids, ("email", "schedule"))
    lab.pending("tuition_queue", 5)
    lab.start("tuition")
    lab.verify(ids)
    lab.total(7_500_000)


if __name__ == "__main__":
    main("Q3", experiment)
