# Demalys деректер қорының сызбасы

```mermaid
erDiagram
    AUTH_USER ||--o{ LEAVE_BALANCE : "қызметкердің қалдығы"
    LEAVE_TYPE ||--o{ LEAVE_BALANCE : "демалыс түрі"
    LEAVE_BALANCE ||--o{ LEAVE_REQUEST : "өтінімдер"
    AUTH_USER o|--o{ LEAVE_REQUEST : "басшы қарайды"

    AUTH_USER {
        bigint id PK
        string username UK
    }
    LEAVE_TYPE {
        bigint id PK
        string name UK
    }
    LEAVE_BALANCE {
        bigint id PK
        bigint employee_id FK
        bigint leave_type_id FK
        int remaining_days
    }
    LEAVE_REQUEST {
        bigint id PK
        bigint balance_id FK
        date start_date
        date end_date
        text note
        string status
        bigint reviewer_id FK "шешімге дейін бос"
        text decision_note
        datetime decided_at
        datetime created_at
        datetime updated_at
    }
```

`LEAVE_BALANCE` кестесінде қызметкер мен демалыс түрінің жұбы бірегей. Рөлдер Django-ның `auth_group` топтары арқылы беріледі. Бекітілген және қабылданбаған өтінімдерде шешім қабылдаған басшы мен шешім уақыты сақталады.