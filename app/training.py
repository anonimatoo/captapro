import json
import random
from collections import defaultdict
from threading import Lock

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits

from .listings import normalize

LOCK = Lock()


def train(db):
    if not LOCK.acquire(blocking=False):
        raise ValueError("Já há treinamento em andamento.")
    try:
        return evaluate(db)
    finally:
        LOCK.release()


def evaluate(db):
    samples = defaultdict(set)
    rows = db.execute("""
        SELECT description, r.category FROM listings AS l
        JOIN reviews AS r ON r.id=(SELECT max(id) FROM reviews WHERE listing=l.id)
        WHERE r.category IN ('PROPRIETARIO_VERIFICADO', 'CORRETOR', 'IMOBILIARIA', 'INTERMEDIARIO')
          AND trim(description)<>''
        ORDER BY l.id DESC LIMIT 4000
    """)
    for description, category in rows:
        features = " ".join(normalize(description[:6000]).split())
        samples[features].add(int(category == "PROPRIETARIO_VERIFICADO"))
    by_class = [[(description, label) for description, values in samples.items() if values == {label}]
                for label in (0, 1)]
    if min(map(len, by_class)) < 10:
        raise ValueError("Revise pelo menos 10 proprietários verificados e 10 intermediários com descrições distintas por classe.")
    train_rows, validation_rows, test_rows = [], [], []
    rng = random.Random(42)
    for entries in by_class:
        rng.shuffle(entries)
        size = len(entries) // 5
        test_rows.extend(entries[:size])
        validation_rows.extend(entries[size:2 * size])
        train_rows.extend(entries[2 * size:])
    x_train, y_train = zip(*train_rows)
    x_val, y_val = zip(*validation_rows)
    x_test, y_test = zip(*test_rows)
    candidates = []
    try:
        with threadpool_limits(limits=1):
            for c in (0.1, 1.0, 10.0):
                model = make_pipeline(
                    TfidfVectorizer(ngram_range=(1, 2), max_features=12000),
                    LogisticRegression(C=c, class_weight="balanced", max_iter=300),
                )
                model.fit(x_train, y_train)
                validation_f1 = f1_score(y_val, model.predict(x_val), zero_division=0)
                candidates.append((validation_f1, model))
            best_score, best = max(candidates, key=lambda candidate: candidate[0])
            predictions = best.predict(x_test)
    except ValueError as exc:
        raise ValueError("O vocabulário das descrições não permite treinar o modelo.") from exc

    matrix = confusion_matrix(y_test, predictions, labels=[0, 1]).tolist()
    report = {
        "model": "TF-IDF + regressão logística",
        "train": len(x_train), "validation": len(x_val), "test": len(x_test),
        "validation_f1": best_score, "precision": precision_score(y_test, predictions, zero_division=0),
        "recall": recall_score(y_test, predictions, zero_division=0),
        "f1": f1_score(y_test, predictions, zero_division=0),
        "matrix": matrix, "false_positives": matrix[0][1], "false_negatives": matrix[1][0],
    }
    db.execute("INSERT INTO training_reports(report) VALUES (?)", (json.dumps(report),))
    return report
