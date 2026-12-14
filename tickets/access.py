EMPLOYEE = "Қызметкер"
SPECIALIST = "IT маманы"


def is_specialist(user):
    return user.is_superuser or user.groups.filter(name=SPECIALIST).exists()


def is_employee(user):
    return user.groups.filter(name=EMPLOYEE).exists()