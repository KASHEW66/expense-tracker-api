import os

from flask import Flask

from . import auth, budgets, categories, db, errors, expenses, reports


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.environ.get("EXPENSE_DB_PATH")
        or os.path.join(app.instance_path, "expenses.sqlite"),
        TOKEN_TTL_HOURS=int(os.environ.get("TOKEN_TTL_HOURS") or 168),
        MAX_PAGE_SIZE=100,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    errors.register(app)

    app.register_blueprint(auth.bp)
    app.register_blueprint(categories.bp)
    app.register_blueprint(expenses.bp)
    app.register_blueprint(budgets.bp)
    app.register_blueprint(reports.bp)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app
