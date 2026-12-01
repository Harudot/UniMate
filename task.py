    


tasks = [
    {
        "id": 1,
        "title": "Java assignment",
        "scheduled_date": "2026-11-26",
        "due_date": "2026-11-28",
        "status": "pending"
    },
    {
        "id": 2,
        "title": "Practice Python lists",
        "scheduled_date": "2026-11-27",
        "due_date": "2026-11-29",
        "status": "pending"
    }
]



if __name__ == "__main__":
    for task in tasks:
        print(task["title"], task["scheduled_date"], task["due_date"], task["status"])
    print(len(tasks))
