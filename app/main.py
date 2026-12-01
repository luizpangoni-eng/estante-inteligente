from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
import csv
import json
import os
import sqlite3
import unicodedata

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from app.model import rank_books

CATALOG = Path(__file__).resolve().parents[1] / 'data' / 'books.csv'


def normalize_tags(tags: list[str]) -> list[str]:
    clean = set()
    for tag in tags:
        text = unicodedata.normalize('NFKD', tag.strip().lower())
        text = ''.join(c for c in text if not unicodedata.combining(c))
        text = '-'.join(text.split())
        if not text or len(text) > 60:
            raise ValueError('Cada etiqueta deve ter entre 1 e 60 caracteres.')
        clean.add(text)
    return sorted(clean)


class Preferences(BaseModel):
    preferences: list[str] = Field(default_factory=list, max_length=30)

    @field_validator('preferences')
    @classmethod
    def validate_preferences(cls, value):
        return normalize_tags(value)


class UserCreate(Preferences):
    name: str = Field(min_length=1, max_length=100)


class User(UserCreate):
    id: int


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=150)
    tags: list[str] = Field(min_length=1, max_length=30)

    @field_validator('tags')
    @classmethod
    def validate_tags(cls, value):
        return normalize_tags(value)


class Book(BookCreate):
    id: int


class Recommendation(Book):
    score: float
    matched_tags: list[str]


class RecommendationResult(BaseModel):
    user_id: int
    strategy: str
    recommendations: list[Recommendation]


def create_app(db_path=None):
    path = Path(db_path or os.getenv('DB_PATH', 'storage/recommender.db'))

    @contextmanager
    def db():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @asynccontextmanager
    async def lifespan(_app):
        path.parent.mkdir(parents=True, exist_ok=True)
        with db() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, preferences TEXT NOT NULL)')
            conn.execute('CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, tags TEXT NOT NULL)')
            with CATALOG.open(encoding='utf-8', newline='') as source:
                for row in csv.DictReader(source):
                    conn.execute('INSERT OR IGNORE INTO books VALUES (?, ?, ?, ?)',
                                 (int(row['id']), row['title'], row['author'], json.dumps(normalize_tags(row['tags'].split('|')))))
        yield

    api = FastAPI(title='Estante Inteligente', version='1.0.0',
                  description='API de recomendação de livros por similaridade de conteúdo.', lifespan=lifespan)

    def unpack(row, key):
        value = dict(row)
        value[key] = json.loads(value[key])
        return value

    def get_user(conn, user_id):
        row = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Usuário não encontrado')
        return unpack(row, 'preferences')

    @api.get('/health', tags=['Sistema'])
    def health():
        with db() as conn:
            conn.execute('SELECT 1')
        return {'status': 'ok'}

    @api.post('/users', response_model=User, status_code=201, tags=['Usuários'])
    def add_user(user: UserCreate):
        with db() as conn:
            cursor = conn.execute('INSERT INTO users(name, preferences) VALUES (?, ?)',
                                  (user.name, json.dumps(user.preferences)))
            return get_user(conn, cursor.lastrowid)

    @api.put('/users/{user_id}/preferences', response_model=User, tags=['Usuários'])
    def update_preferences(user_id: int, body: Preferences):
        with db() as conn:
            get_user(conn, user_id)
            conn.execute('UPDATE users SET preferences = ? WHERE id = ?',
                         (json.dumps(body.preferences), user_id))
            return get_user(conn, user_id)

    @api.get('/items', response_model=list[Book], tags=['Livros'])
    def list_books():
        with db() as conn:
            return [unpack(row, 'tags') for row in conn.execute('SELECT * FROM books ORDER BY id')]

    @api.post('/items', response_model=Book, status_code=201, tags=['Livros'])
    def add_book(book: BookCreate):
        with db() as conn:
            cursor = conn.execute('INSERT INTO books(title, author, tags) VALUES (?, ?, ?)',
                                  (book.title, book.author, json.dumps(book.tags)))
            return {'id': cursor.lastrowid, **book.model_dump()}

    @api.get('/users/{user_id}/recommendations', response_model=RecommendationResult, tags=['Recomendações'])
    def recommend(user_id: int, limit: int = Query(5, ge=1, le=100)):
        with db() as conn:
            user = get_user(conn, user_id)
            books = [unpack(row, 'tags') for row in conn.execute('SELECT * FROM books')]
        result = rank_books(books, user['preferences'], limit)
        strategy = 'content_based' if result and result[0]['score'] > 0 else 'catalog_fallback'
        return {'user_id': user_id, 'strategy': strategy, 'recommendations': result}

    return api


app = create_app()
