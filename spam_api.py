# ai-module/spam_api.py
from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import re
import os

app = Flask(__name__)
CORS(app)

# ── Load Model ──
MODEL_PATH = 'sonelgaz_spam_model.pkl'

if not os.path.exists(MODEL_PATH):
    print("❌ Model not found!")
    exit(1)

model = joblib.load(MODEL_PATH)
print("✅ Model loaded!")

def clean_text(text):
    text = str(text).lower().strip()
    text = re.sub(r'http\S+|www\.\S+', ' ', text)
    text = re.sub(r'\S+@\S+', ' ', text)
    text = re.sub(r'[^a-zA-ZÀ-ÿ\u0600-\u06FF\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def rule_check(title, description):
    combined = f"{title} {description}".strip()
    if len(combined) < 20:
        return True, "Message trop court"
    words = combined.split()
    if len(words) < 4:
        return True, "Pas assez de mots"
    unique_ratio = len(set(words)) / len(words)
    if unique_ratio < 0.35:
        return True, "Trop de mots répétitifs"
    if re.search(r'http|www\.', combined):
        return True, "Les liens ne sont pas autorisés"
    return False, None

@app.route('/api/spam/check', methods=['POST'])
def check_spam():
    try:
        data        = request.get_json()
        title       = data.get('title', '').strip()
        description = data.get('description', '').strip()

        if not title and not description:
            return jsonify({
                'isSpam'    : True,
                'confidence': 100.0,
                'reason'    : 'Aucun contenu fourni',
                'action'    : 'block'
            })

        # Step 1: Rule check
        is_spam, reason = rule_check(title, description)
        if is_spam:
            return jsonify({
                'isSpam'    : True,
                'confidence': 95.0,
                'reason'    : reason,
                'action'    : 'block'
            })

        # Step 2: ML Model
        combined  = f"{title} {description}"
        cleaned   = clean_text(combined)
        pred      = model.predict([cleaned])[0]

        try:
            proba     = model.predict_proba([cleaned])[0]
            # proba[0] = probability of REJECT
            # proba[1] = probability of VALID
            spam_prob = float(proba[0]) * 100
        except:
            spam_prob = 90.0 if pred == 0 else 10.0

        # pred == 0 means REJECT
        # pred == 1 means VALID
        is_spam = (pred == 0) and (spam_prob > 70)

        return jsonify({
            'isSpam'    : bool(is_spam),
            'confidence': round(spam_prob, 2),
            'reason'    : 'Contenu non pertinent détecté' if is_spam else 'Soumission valide',
            'action'    : 'block' if is_spam else 'allow'
        })

    except Exception as e:
        print(f"Error: {e}")
        # If AI fails → allow (fail safe)
        return jsonify({
            'isSpam'    : False,
            'confidence': 0,
            'reason'    : 'AI unavailable',
            'action'    : 'allow'
        })

@app.route('/api/spam/health', methods=['GET'])
def health():
    return jsonify({'status': 'running', 'port': 5001})

if __name__ == '__main__':
    print("🤖 Spam Filter API → http://localhost:5001")
    app.run(debug=True, port=5001)