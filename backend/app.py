from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "ketorecipe.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


app = FastAPI(
    title="Keto Recipe Book API",
    version="0.1.0",
    description="FastAPI + SQLite backend for the monthly keto recipe book.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RecipeIngredientIn(BaseModel):
    ingredient_name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    amount: Optional[float] = None
    unit: str = ""
    note: str = ""
    is_condiment: bool = False


class RecipeStepIn(BaseModel):
    step_no: int = Field(ge=1)
    content: str = Field(min_length=1)


class RecipeIn(BaseModel):
    title: str = Field(min_length=1)
    category: str = Field(min_length=1)
    description: str = ""
    servings: int = Field(default=1, ge=1)
    prep_time: int = Field(default=0, ge=0)
    difficulty: str = "medium"
    keto_score: int = Field(default=0, ge=0, le=100)
    kcal: int = Field(default=0, ge=0)
    carb: float = Field(default=0)
    protein: float = Field(default=0)
    fat: float = Field(default=0)
    meal_type: str = "dinner"
    schedule_type: str = "daily"
    scheduled_day: Optional[int] = Field(default=None, ge=1, le=31)
    ingredients: list[RecipeIngredientIn] = Field(default_factory=list)
    steps: list[RecipeStepIn] = Field(default_factory=list)


class RecipeUpdateIn(RecipeIn):
    title: Optional[str] = Field(default=None, min_length=1)
    category: Optional[str] = Field(default=None, min_length=1)


class FridgeRecommendationIn(BaseModel):
    ingredients: list[str] = Field(default_factory=list)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def fetch_recipe_bundle(conn: sqlite3.Connection, recipe_id: int) -> dict[str, Any]:
    recipe = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if recipe is None:
        raise HTTPException(status_code=404, detail="Recipe not found")

    ingredients = conn.execute(
        """
        SELECT
            ri.id,
            i.name AS ingredient_name,
            i.category,
            i.is_condiment,
            ri.amount,
            ri.unit,
            ri.note
        FROM recipe_ingredients ri
        JOIN ingredients i ON i.id = ri.ingredient_id
        WHERE ri.recipe_id = ?
        ORDER BY i.category, i.name
        """,
        (recipe_id,),
    ).fetchall()

    steps = conn.execute(
        "SELECT step_no, content FROM recipe_steps WHERE recipe_id = ? ORDER BY step_no",
        (recipe_id,),
    ).fetchall()

    payload = row_to_dict(recipe)
    payload["ingredients"] = [row_to_dict(row) for row in ingredients]
    payload["steps"] = [row_to_dict(row) for row in steps]
    return payload


def upsert_ingredient(conn: sqlite3.Connection, ingredient: RecipeIngredientIn) -> int:
    row = conn.execute(
        "SELECT id FROM ingredients WHERE name = ?",
        (ingredient.ingredient_name,),
    ).fetchone()
    if row:
        conn.execute(
            """
            UPDATE ingredients
            SET category = ?, is_condiment = ?
            WHERE id = ?
            """,
            (ingredient.category, int(ingredient.is_condiment), row["id"]),
        )
        return int(row["id"])

    cursor = conn.execute(
        """
        INSERT INTO ingredients (name, category, is_condiment)
        VALUES (?, ?, ?)
        """,
        (ingredient.ingredient_name, ingredient.category, int(ingredient.is_condiment)),
    )
    return int(cursor.lastrowid)


def log_recipe_history(conn: sqlite3.Connection, recipe_id: Optional[int], action_type: str, payload: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO recipe_history (recipe_id, action_type, payload)
        VALUES (?, ?, ?)
        """,
        (recipe_id, action_type, json.dumps(payload, ensure_ascii=False)),
    )


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/recipes")
def list_recipes(
    category: Optional[str] = None,
    schedule_type: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    with get_connection() as conn:
        query = "SELECT * FROM recipes WHERE 1=1"
        params: list[Any] = []
        if category:
            query += " AND category = ?"
            params.append(category)
        if schedule_type:
            query += " AND schedule_type = ?"
            params.append(schedule_type)
        query += " ORDER BY scheduled_day IS NULL, scheduled_day, id LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
        return [row_to_dict(row) for row in rows]


@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        return fetch_recipe_bundle(conn, recipe_id)


@app.post("/recipes")
def create_recipe(payload: RecipeIn) -> dict[str, Any]:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO recipes (
                title, category, description, servings, prep_time, difficulty,
                keto_score, kcal, carb, protein, fat, meal_type, schedule_type, scheduled_day
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.title,
                payload.category,
                payload.description,
                payload.servings,
                payload.prep_time,
                payload.difficulty,
                payload.keto_score,
                payload.kcal,
                payload.carb,
                payload.protein,
                payload.fat,
                payload.meal_type,
                payload.schedule_type,
                payload.scheduled_day,
            ),
        )
        recipe_id = int(cursor.lastrowid)

        for ingredient in payload.ingredients:
            ingredient_id = upsert_ingredient(conn, ingredient)
            conn.execute(
                """
                INSERT INTO recipe_ingredients (recipe_id, ingredient_id, amount, unit, note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (recipe_id, ingredient_id, ingredient.amount, ingredient.unit, ingredient.note),
            )

        for step in payload.steps:
            conn.execute(
                """
                INSERT INTO recipe_steps (recipe_id, step_no, content)
                VALUES (?, ?, ?)
                """,
                (recipe_id, step.step_no, step.content),
            )

        log_recipe_history(conn, recipe_id, "create", payload.model_dump())
        conn.commit()
        return fetch_recipe_bundle(conn, recipe_id)


@app.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: int, payload: RecipeUpdateIn, duplicate: bool = False) -> dict[str, Any]:
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Recipe not found")

        if duplicate:
            bundle = fetch_recipe_bundle(conn, recipe_id)
            update_data = payload.model_dump(exclude_unset=True, exclude_none=True)
            created = create_recipe(
                RecipeIn(
                    title=update_data.get("title") or f"{bundle['title']} (copy)",
                    category=update_data.get("category") or bundle["category"],
                    description=update_data.get("description", bundle["description"]),
                    servings=update_data.get("servings", bundle["servings"]),
                    prep_time=update_data.get("prep_time", bundle["prep_time"]),
                    difficulty=update_data.get("difficulty", bundle["difficulty"]),
                    keto_score=update_data.get("keto_score", bundle["keto_score"]),
                    kcal=update_data.get("kcal", bundle["kcal"]),
                    carb=update_data.get("carb", bundle["carb"]),
                    protein=update_data.get("protein", bundle["protein"]),
                    fat=update_data.get("fat", bundle["fat"]),
                    meal_type=update_data.get("meal_type", bundle["meal_type"]),
                    schedule_type=update_data.get("schedule_type", bundle["schedule_type"]),
                    scheduled_day=update_data.get("scheduled_day", bundle["scheduled_day"]),
                    ingredients=[
                        RecipeIngredientIn(
                            ingredient_name=item["ingredient_name"],
                            category=item["category"],
                            amount=item["amount"],
                            unit=item["unit"],
                            note=item["note"],
                            is_condiment=bool(item["is_condiment"]),
                        )
                        for item in bundle["ingredients"]
                    ],
                    steps=[
                        RecipeStepIn(step_no=item["step_no"], content=item["content"])
                        for item in bundle["steps"]
                    ],
                )
            )
            log_recipe_history(conn, recipe_id, "duplicate_to_new", {"new_recipe_id": created["id"]})
            conn.commit()
            return created

        updated = payload.model_dump(exclude_unset=True, exclude_none=True)
        fields = [
            "title",
            "category",
            "description",
            "servings",
            "prep_time",
            "difficulty",
            "keto_score",
            "kcal",
            "carb",
            "protein",
            "fat",
            "meal_type",
            "schedule_type",
            "scheduled_day",
        ]
        updates: list[str] = []
        params: list[Any] = []
        for field in fields:
            if field in updated:
                updates.append(f"{field} = ?")
                params.append(updated[field])

        if updates:
            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(recipe_id)
            conn.execute(
                f"UPDATE recipes SET {', '.join(updates)} WHERE id = ?",
                params,
            )

        if "ingredients" in updated:
            conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
            for ingredient in payload.ingredients:
                ingredient_id = upsert_ingredient(conn, ingredient)
                conn.execute(
                    """
                    INSERT INTO recipe_ingredients (recipe_id, ingredient_id, amount, unit, note)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (recipe_id, ingredient_id, ingredient.amount, ingredient.unit, ingredient.note),
                )

        if "steps" in updated:
            conn.execute("DELETE FROM recipe_steps WHERE recipe_id = ?", (recipe_id,))
            for step in payload.steps:
                conn.execute(
                    """
                    INSERT INTO recipe_steps (recipe_id, step_no, content)
                    VALUES (?, ?, ?)
                    """,
                    (recipe_id, step.step_no, step.content),
                )

        log_recipe_history(conn, recipe_id, "update", payload.model_dump(exclude_unset=True))
        conn.commit()
        return fetch_recipe_bundle(conn, recipe_id)


@app.post("/recipes/{recipe_id}/duplicate")
def duplicate_recipe(recipe_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        bundle = fetch_recipe_bundle(conn, recipe_id)
        new_title = f"{bundle['title']} (copy)"
        created = create_recipe(
            RecipeIn(
                title=new_title,
                category=bundle["category"],
                description=bundle["description"],
                servings=bundle["servings"],
                prep_time=bundle["prep_time"],
                difficulty=bundle["difficulty"],
                keto_score=bundle["keto_score"],
                kcal=bundle["kcal"],
                carb=bundle["carb"],
                protein=bundle["protein"],
                fat=bundle["fat"],
                meal_type=bundle["meal_type"],
                schedule_type=bundle["schedule_type"],
                scheduled_day=bundle["scheduled_day"],
                ingredients=[
                    RecipeIngredientIn(
                        ingredient_name=item["ingredient_name"],
                        category=item["category"],
                        amount=item["amount"],
                        unit=item["unit"],
                        note=item["note"],
                        is_condiment=bool(item["is_condiment"]),
                    )
                    for item in bundle["ingredients"]
                ],
                steps=[
                    RecipeStepIn(step_no=item["step_no"], content=item["content"])
                    for item in bundle["steps"]
                ],
            )
        )
        log_recipe_history(conn, recipe_id, "duplicate", {"new_recipe_id": created["id"]})
        conn.commit()
        return created


@app.get("/ingredients")
def list_ingredients(
    category: Optional[str] = None,
    include_condiments: bool = True,
) -> list[dict[str, Any]]:
    with get_connection() as conn:
        query = "SELECT * FROM ingredients WHERE 1=1"
        params: list[Any] = []
        if category:
            query += " AND category = ?"
            params.append(category)
        if not include_condiments:
            query += " AND is_condiment = 0"
        query += " ORDER BY category, name"
        rows = conn.execute(query, params).fetchall()
        return [row_to_dict(row) for row in rows]


@app.post("/recommendations/fridge")
def recommend_from_fridge(
    payload: FridgeRecommendationIn,
    limit: int = Query(default=10, ge=1, le=50),
) -> list[dict[str, Any]]:
    normalized = {item.strip().lower() for item in payload.ingredients if item.strip()}
    if not normalized:
        return []

    with get_connection() as conn:
        recipes = conn.execute("SELECT * FROM recipes").fetchall()
        ranked: list[dict[str, Any]] = []

        for recipe in recipes:
            recipe_ingredients = conn.execute(
                """
                SELECT i.name, i.is_condiment
                FROM recipe_ingredients ri
                JOIN ingredients i ON i.id = ri.ingredient_id
                WHERE ri.recipe_id = ?
                """,
                (recipe["id"],),
            ).fetchall()

            usable = [item for item in recipe_ingredients if not item["is_condiment"]]
            if not usable:
                continue

            matched = sum(1 for item in usable if item["name"].strip().lower() in normalized)
            missing = [item["name"] for item in usable if item["name"].strip().lower() not in normalized]
            score = matched / len(usable)
            ranked.append(
                {
                    "recipe": row_to_dict(recipe),
                    "match_score": round(score, 4),
                    "matched_count": matched,
                    "required_count": len(usable),
                    "missing_ingredients": missing,
                }
            )

        ranked.sort(
            key=lambda item: (
                item["match_score"],
                item["recipe"]["keto_score"],
                -item["recipe"]["prep_time"],
            ),
            reverse=True,
        )
        return ranked[:limit]


@app.get("/calendar/month")
def calendar_month(
    year: int,
    month: int,
) -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM recipes
            WHERE scheduled_day IS NOT NULL
            ORDER BY scheduled_day, id
            """,
            (),
        ).fetchall()
        return {
            "year": year,
            "month": month,
            "recipes": [row_to_dict(row) for row in rows],
        }


@app.get("/calendar/week")
def calendar_week(
    week: int,
    month: int = Query(default=7, ge=1, le=12),
    year: int = Query(default=2026, ge=2000, le=2100),
) -> dict[str, Any]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM recipes
            WHERE scheduled_day BETWEEN ? AND ?
            ORDER BY scheduled_day, id
            """,
            ((week - 1) * 7 + 1, week * 7),
        ).fetchall()
        return {
            "year": year,
            "month": month,
            "week": week,
            "recipes": [row_to_dict(row) for row in rows],
        }


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Keto Recipe Book API"}
