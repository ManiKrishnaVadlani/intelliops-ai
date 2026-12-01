import json
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import text


def open_thread(db, user, thread, dataset, product, store):
    params = {
        "ws": user["workspace_id"],
        "user": user["id"],
        "dataset": dataset,
        "product": product,
        "store": store,
    }
    if thread is None:
        return uuid4(), []
    params["id"] = thread
    found = db.execute(
        text("""
        SELECT id FROM conversations WHERE id=:id AND workspace_id=:ws AND user_id=:user
          AND dataset=:dataset AND product=:product AND store=:store
    """),
        params,
    ).scalar_one_or_none()
    if found is None:
        raise HTTPException(404, "Conversation not found")
    return thread, turns(db, thread, 6)


def turns(db, thread, limit=50):
    rows = db.execute(
        text("""
        SELECT question,response FROM conversation_turns WHERE conversation_id=:id ORDER BY id DESC LIMIT :limit
    """),
        {"id": thread, "limit": limit},
    ).mappings()
    return [dict(row) for row in reversed(list(rows))]


def save(db, user, key, dataset, product, store, question, response):
    db.execute(
        text("""
        INSERT INTO conversations (id,workspace_id,user_id,dataset,product,store)
        VALUES (:id,:ws,:user,:dataset,:product,:store) ON CONFLICT (id) DO NOTHING
    """),
        {
            "id": key,
            "ws": user["workspace_id"],
            "user": user["id"],
            "dataset": dataset,
            "product": product,
            "store": store,
        },
    )
    db.execute(
        text("""
        INSERT INTO conversation_turns (conversation_id,question,response)
        VALUES (:id,:question,CAST(:response AS jsonb))
    """),
        {
            "id": key,
            "question": question,
            "response": json.dumps(response, default=str),
        },
    )
    db.commit()
