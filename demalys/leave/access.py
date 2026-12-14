EMPLOYEE = "Қызметкер"
MANAGER = "Басшы"


def is_manager(user):
    return user.is_superuser or user.groups.filter(name=MANAGER).exists()


def is_employee(user):
    return user.groups.filter(name=EMPLOYEE).exists()