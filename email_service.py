from common import run_service, service_parser


def notify(event):
    return f"Đã gửi email cho SV {event['student_id']} đăng ký môn {event['course_id']}"


if __name__ == "__main__":
    run_service("email", notify, service_parser().parse_args().shared)
