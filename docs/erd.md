# Qoldau деректер қорының сызбасы

```mermaid
erDiagram
    AUTH_USER ||--o{ TICKET : "тіркейді"
    AUTH_USER o|--o{ TICKET : "орындайды"
    CATEGORY ||--o{ TICKET : "жіктейді"
    TICKET ||--o{ TICKET_EVENT : "тарихын сақтайды"
    AUTH_USER ||--o{ TICKET_EVENT : "әрекет жасайды"

    AUTH_USER {
        bigint id PK
        string username UK
    }
    CATEGORY {
        bigint id PK
        string name UK
    }
    TICKET {
        bigint id PK
        bigint author_id FK
        bigint assignee_id FK "тағайындалмауы мүмкін"
        bigint category_id FK
        string title
        text description
        string status
        string priority
        text resolution
        datetime created_at
        datetime updated_at
    }
    TICKET_EVENT {
        bigint id PK
        bigint ticket_id FK
        bigint actor_id FK
        string action
        string status
        datetime created_at
    }
```

Әр өтінім бір санатқа және бір авторға тиесілі. Өтінім тіркелген сәтте жауапты маман тағайындалмауы мүмкін. Мамандар мен қызметкерлер Django-ның `auth_group` топтары арқылы анықталады. Әр әрекет жазбасында әрекет жасаған пайдаланушы, әрекеттен кейінгі күй және уақыт сақталады.