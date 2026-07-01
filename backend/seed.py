from __future__ import annotations

import argparse
import random
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "ketorecipe.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


@dataclass(frozen=True)
class RecipeTemplate:
    suffix: str
    category: str
    meal_type: str
    prep_time: int
    difficulty: str
    keto_score: int
    base_kcal: int
    base_carb: float
    base_protein: float
    base_fat: float
    description: str
    step_patterns: tuple[str, str, str]


PROTEINS = [
    ("닭가슴살", "육류"),
    ("소고기", "육류"),
    ("돼지고기", "육류"),
    ("연어", "해산물"),
    ("새우", "해산물"),
    ("참치", "해산물"),
    ("달걀", "달걀"),
    ("두부", "두류"),
    ("오리고기", "육류"),
    ("베이컨", "육류"),
]

VEGETABLES = [
    ("브로콜리", "채소"),
    ("시금치", "채소"),
    ("양배추", "채소"),
    ("버섯", "채소"),
    ("아스파라거스", "채소"),
    ("애호박", "채소"),
    ("파프리카", "채소"),
    ("콜리플라워", "채소"),
    ("청경채", "채소"),
    ("케일", "채소"),
    ("가지", "채소"),
    ("양상추", "채소"),
]

TEMPLATES: tuple[RecipeTemplate, ...] = (
    RecipeTemplate(
        suffix="버터구이",
        category="저녁",
        meal_type="dinner",
        prep_time=25,
        difficulty="easy",
        keto_score=92,
        base_kcal=340,
        base_carb=7.0,
        base_protein=24.0,
        base_fat=22.0,
        description="팬에서 재료의 수분을 살리고 버터 향을 더한 기본형 키토 메뉴.",
        step_patterns=(
            "{protein}과 {veg}를 한입 크기로 손질한다.",
            "팬에 버터와 올리브오일을 두르고 {protein}을 먼저 익힌다.",
            "{veg}와 양념을 넣어 마무리한 뒤 따뜻하게 담아낸다.",
        ),
    ),
    RecipeTemplate(
        suffix="크림수프",
        category="점심",
        meal_type="lunch",
        prep_time=20,
        difficulty="easy",
        keto_score=88,
        base_kcal=280,
        base_carb=8.0,
        base_protein=14.0,
        base_fat=20.0,
        description="채소와 유제품을 활용한 부드러운 저탄고지 수프.",
        step_patterns=(
            "{veg}와 보조 재료를 준비해 냄비에 넣는다.",
            "생크림과 육수를 더해 약불에서 끓이며 농도를 맞춘다.",
            "소금과 후추로 간을 정리한 뒤 그릇에 담는다.",
        ),
    ),
    RecipeTemplate(
        suffix="치즈오믈렛",
        category="아침",
        meal_type="breakfast",
        prep_time=15,
        difficulty="easy",
        keto_score=94,
        base_kcal=260,
        base_carb=4.0,
        base_protein=18.0,
        base_fat=18.0,
        description="아침에 부담 없이 먹기 좋은 달걀과 치즈 중심의 메뉴.",
        step_patterns=(
            "달걀을 풀어 {veg}를 섞는다.",
            "팬에 버터를 녹여 달걀물을 천천히 익힌다.",
            "치즈를 올려 반으로 접어 마무리한다.",
        ),
    ),
    RecipeTemplate(
        suffix="아보카도볼",
        category="점심",
        meal_type="lunch",
        prep_time=18,
        difficulty="easy",
        keto_score=93,
        base_kcal=310,
        base_carb=6.0,
        base_protein=22.0,
        base_fat=21.0,
        description="신선한 채소와 단백질을 한 그릇에 담는 키토 볼.",
        step_patterns=(
            "{protein}을 구워 한입 크기로 썬다.",
            "볼에 {veg}와 아보카도, 치즈를 담는다.",
            "드레싱을 더해 섞은 뒤 마무리한다.",
        ),
    ),
    RecipeTemplate(
        suffix="샐러드",
        category="점심",
        meal_type="lunch",
        prep_time=12,
        difficulty="easy",
        keto_score=90,
        base_kcal=240,
        base_carb=5.0,
        base_protein=20.0,
        base_fat=16.0,
        description="냉장고 재료를 빠르게 활용하는 기본 샐러드.",
        step_patterns=(
            "{veg}와 잎채소를 씻어 준비한다.",
            "{protein}을 구워 차갑게 식힌다.",
            "모든 재료를 섞고 가벼운 드레싱으로 마무리한다.",
        ),
    ),
    RecipeTemplate(
        suffix="상추랩",
        category="간식",
        meal_type="snack",
        prep_time=15,
        difficulty="easy",
        keto_score=91,
        base_kcal=220,
        base_carb=4.5,
        base_protein=21.0,
        base_fat=14.0,
        description="빵 대신 상추로 감싸 먹는 가벼운 한입 메뉴.",
        step_patterns=(
            "{protein}을 구워 잘게 썰고 {veg}를 준비한다.",
            "상추에 재료를 올리고 치즈를 더한다.",
            "단단하게 말아 한입 크기로 낸다.",
        ),
    ),
    RecipeTemplate(
        suffix="오븐구이",
        category="저녁",
        meal_type="dinner",
        prep_time=30,
        difficulty="medium",
        keto_score=95,
        base_kcal=390,
        base_carb=6.0,
        base_protein=28.0,
        base_fat=26.0,
        description="치즈와 채소를 함께 굽는 풍미형 메인 메뉴.",
        step_patterns=(
            "{protein}과 {veg}를 오븐용 그릇에 담는다.",
            "치즈와 크림을 올려 오븐에서 노릇하게 굽는다.",
            "표면이 갈색이 되면 꺼내 잠시 식힌 뒤 낸다.",
        ),
    ),
    RecipeTemplate(
        suffix="볶음",
        category="저녁",
        meal_type="dinner",
        prep_time=22,
        difficulty="easy",
        keto_score=89,
        base_kcal=330,
        base_carb=7.0,
        base_protein=25.0,
        base_fat=20.0,
        description="프라이팬 하나로 완성하는 기본 볶음 요리.",
        step_patterns=(
            "{protein}를 먼저 익혀 육즙을 잡는다.",
            "{veg}를 더해 센 불에서 빠르게 볶는다.",
            "간을 맞춘 뒤 불을 끄고 바로 담는다.",
        ),
    ),
    RecipeTemplate(
        suffix="그라탱",
        category="저녁",
        meal_type="dinner",
        prep_time=28,
        difficulty="medium",
        keto_score=90,
        base_kcal=360,
        base_carb=8.0,
        base_protein=23.0,
        base_fat=24.0,
        description="크림과 치즈를 활용한 진한 오븐 메뉴.",
        step_patterns=(
            "{veg}와 {protein}을 팬에서 한 번 익힌다.",
            "크림과 치즈를 얹어 오븐에 넣는다.",
            "표면이 노릇해지면 꺼내 따뜻하게 낸다.",
        ),
    ),
    RecipeTemplate(
        suffix="커리",
        category="저녁",
        meal_type="dinner",
        prep_time=26,
        difficulty="medium",
        keto_score=87,
        base_kcal=370,
        base_carb=9.0,
        base_protein=25.0,
        base_fat=23.0,
        description="향신료와 코코넛 크림으로 만드는 저탄수 커리.",
        step_patterns=(
            "{protein}과 {veg}를 기름에 볶아 향을 낸다.",
            "코코넛 크림과 육수를 넣어 약불로 끓인다.",
            "농도가 맞으면 그릇에 담아 마무리한다.",
        ),
    ),
    RecipeTemplate(
        suffix="에그머핀",
        category="아침",
        meal_type="breakfast",
        prep_time=20,
        difficulty="easy",
        keto_score=96,
        base_kcal=230,
        base_carb=3.0,
        base_protein=19.0,
        base_fat=15.0,
        description="미리 만들어 두기 좋은 단백질형 아침 메뉴.",
        step_patterns=(
            "머핀 틀에 {veg}와 {protein}을 담는다.",
            "달걀물을 부어 고르게 섞는다.",
            "오븐에서 익혀 식힌 뒤 보관한다.",
        ),
    ),
    RecipeTemplate(
        suffix="크리스피스낵",
        category="간식",
        meal_type="snack",
        prep_time=10,
        difficulty="easy",
        keto_score=86,
        base_kcal=180,
        base_carb=4.0,
        base_protein=12.0,
        base_fat=11.0,
        description="짧은 시간에 준비할 수 있는 가벼운 간식.",
        step_patterns=(
            "{protein}와 {veg}를 작게 손질한다.",
            "팬이나 에어프라이어에서 바삭하게 익힌다.",
            "기호에 맞게 치즈나 견과류를 더한다.",
        ),
    ),
)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def reset_database(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM recipe_steps")
    conn.execute("DELETE FROM recipe_ingredients")
    conn.execute("DELETE FROM recipe_history")
    conn.execute("DELETE FROM recipes")
    conn.execute("DELETE FROM ingredients")
    conn.execute(
        "DELETE FROM sqlite_sequence WHERE name IN ('recipes', 'ingredients', 'recipe_ingredients', 'recipe_steps', 'recipe_history')"
    )


def upsert_ingredient(conn: sqlite3.Connection, name: str, category: str, is_condiment: bool = False) -> int:
    row = conn.execute("SELECT id FROM ingredients WHERE name = ?", (name,)).fetchone()
    if row:
        conn.execute(
            "UPDATE ingredients SET category = ?, is_condiment = ? WHERE id = ?",
            (category, int(is_condiment), row["id"]),
        )
        return int(row["id"])

    cursor = conn.execute(
        "INSERT INTO ingredients (name, category, is_condiment) VALUES (?, ?, ?)",
        (name, category, int(is_condiment)),
    )
    return int(cursor.lastrowid)


def add_recipe(conn: sqlite3.Connection, recipe: dict[str, Any]) -> int:
    cursor = conn.execute(
        """
        INSERT INTO recipes (
            title, category, description, servings, prep_time, difficulty,
            keto_score, kcal, carb, protein, fat, meal_type, schedule_type, scheduled_day
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            recipe["title"],
            recipe["category"],
            recipe["description"],
            recipe["servings"],
            recipe["prep_time"],
            recipe["difficulty"],
            recipe["keto_score"],
            recipe["kcal"],
            recipe["carb"],
            recipe["protein"],
            recipe["fat"],
            recipe["meal_type"],
            recipe["schedule_type"],
            recipe["scheduled_day"],
        ),
    )
    recipe_id = int(cursor.lastrowid)

    for ingredient in recipe["ingredients"]:
        ingredient_id = upsert_ingredient(
            conn,
            ingredient["name"],
            ingredient["category"],
            ingredient.get("is_condiment", False),
        )
        conn.execute(
            """
            INSERT INTO recipe_ingredients (recipe_id, ingredient_id, amount, unit, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                recipe_id,
                ingredient_id,
                ingredient["amount"],
                ingredient["unit"],
                ingredient.get("note", ""),
            ),
        )

    for step in recipe["steps"]:
        conn.execute(
            """
            INSERT INTO recipe_steps (recipe_id, step_no, content)
            VALUES (?, ?, ?)
            """,
            (recipe_id, step["step_no"], step["content"]),
        )

    conn.execute(
        """
        INSERT INTO recipe_history (recipe_id, action_type, payload)
        VALUES (?, ?, ?)
        """,
        (recipe_id, "seed", f"Seeded recipe: {recipe['title']}"),
    )
    return recipe_id


def build_extra(name: str, category: str, amount: Any, unit: str, note: str = "", is_condiment: bool = False) -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "amount": amount,
        "unit": unit,
        "note": note,
        "is_condiment": is_condiment,
    }


def build_recipe(template: RecipeTemplate, protein: tuple[str, str], vegetable: tuple[str, str], index: int, rng: random.Random) -> dict[str, Any]:
    protein_name, protein_category = protein
    vegetable_name, vegetable_category = vegetable
    title = f"{protein_name} {vegetable_name} {template.suffix}"

    recipe_extras = [
        build_extra("소금", "양념", 1, "pinch", is_condiment=True),
        build_extra("후추", "양념", 1, "pinch", is_condiment=True),
        build_extra("마늘", "양념", 1, "쪽", is_condiment=True),
    ]

    if template.suffix in {"버터구이", "오븐구이", "그라탱"}:
        recipe_extras.append(build_extra("버터", "유제품", 10, "g"))
        recipe_extras.append(build_extra("모짜렐라치즈", "유제품", 30, "g"))
    elif template.suffix in {"크림수프", "커리"}:
        recipe_extras.append(build_extra("생크림", "유제품", 50, "ml"))
        recipe_extras.append(build_extra("치킨육수", "기타", 200, "ml"))
    elif template.suffix in {"아보카도볼", "샐러드", "상추랩"}:
        recipe_extras.append(build_extra("아보카도", "과일", 1 / 2, "개"))
        recipe_extras.append(build_extra("올리브오일", "양념", 1, "T", is_condiment=True))
        recipe_extras.append(build_extra("상추", "채소", 4, "장"))
    elif template.suffix in {"치즈오믈렛", "에그머핀"}:
        recipe_extras.append(build_extra("달걀", "달걀", 2, "개"))
        recipe_extras.append(build_extra("모짜렐라치즈", "유제품", 30, "g"))
    elif template.suffix in {"볶음"}:
        recipe_extras.append(build_extra("올리브오일", "양념", 1, "T", is_condiment=True))
        recipe_extras.append(build_extra("버터", "유제품", 10, "g"))
    else:
        recipe_extras.append(build_extra("아몬드가루", "견과류", 20, "g"))
        recipe_extras.append(build_extra("치아씨드", "견과류", 10, "g"))

    if index % 4 == 0:
        recipe_extras.append(build_extra("그릭요거트", "유제품", 80, "g"))
    if index % 5 == 0:
        recipe_extras.append(build_extra("아몬드", "견과류", 15, "g"))

    ingredients = [
        build_extra(protein_name, protein_category, 120, "g"),
        build_extra(vegetable_name, vegetable_category, 80, "g"),
        *recipe_extras,
    ]

    steps = [
        {"step_no": 1, "content": template.step_patterns[0].format(protein=protein_name, veg=vegetable_name)},
        {"step_no": 2, "content": template.step_patterns[1].format(protein=protein_name, veg=vegetable_name)},
        {"step_no": 3, "content": template.step_patterns[2].format(protein=protein_name, veg=vegetable_name)},
    ]

    nutrition_shift = rng.randint(-15, 20)
    carb_shift = rng.uniform(-1.2, 1.6)
    protein_shift = rng.uniform(-2.0, 3.5)
    fat_shift = rng.uniform(-1.8, 2.8)

    is_day_recipe = index < 31
    scheduled_day = index + 1 if is_day_recipe else None

    return {
        "title": title,
        "category": template.category,
        "description": template.description,
        "servings": 2,
        "prep_time": template.prep_time,
        "difficulty": template.difficulty,
        "keto_score": max(75, min(99, template.keto_score + rng.randint(-3, 3))),
        "kcal": max(120, int(template.base_kcal + nutrition_shift)),
        "carb": round(max(1.0, template.base_carb + carb_shift), 1),
        "protein": round(max(8.0, template.base_protein + protein_shift), 1),
        "fat": round(max(8.0, template.base_fat + fat_shift), 1),
        "meal_type": template.meal_type,
        "schedule_type": "daily" if is_day_recipe else "library",
        "scheduled_day": scheduled_day,
        "ingredients": ingredients,
        "steps": steps,
    }


def generate_recipes() -> list[dict[str, Any]]:
    rng = random.Random(20260701)
    recipes: list[dict[str, Any]] = []

    for template_index, template in enumerate(TEMPLATES):
        for variant_index in range(10):
            protein = PROTEINS[(template_index + variant_index) % len(PROTEINS)]
            vegetable = VEGETABLES[(template_index * 2 + variant_index) % len(VEGETABLES)]
            recipes.append(build_recipe(template, protein, vegetable, len(recipes), rng))

    return recipes


def seed_database(reset: bool = False) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        ensure_schema(conn)

        existing_count = conn.execute("SELECT COUNT(*) AS count FROM recipes").fetchone()["count"]
        if existing_count and not reset:
            print(f"recipes already exist: {existing_count}. Use --reset to reseed.")
            return

        if reset:
            reset_database(conn)

        recipes = generate_recipes()
        for recipe in recipes:
            add_recipe(conn, recipe)

        conn.commit()
        print(f"seeded {len(recipes)} recipes")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Keto Recipe Book SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Clear existing data before seeding.")
    args = parser.parse_args()
    seed_database(reset=args.reset)


if __name__ == "__main__":
    main()
