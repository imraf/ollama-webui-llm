from flask import Flask, request, jsonify, send_from_directory
from werkzeug.exceptions import BadRequest
from functools import wraps
import ollama
import os

app = Flask(__name__)

# Ollama configuration
OLLAMA_HOST = "http://localhost:11434"

# API Key configuration
API_KEY = os.environ.get('API_KEY')

# Default model configuration
DEFAULT_MODEL = os.environ.get('DEFAULT_MODEL')


def require_api_key(f):
    """Decorator to require API key authentication for endpoints."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not API_KEY:
            # If no API key is configured, allow access (backward compatibility)
            return f(*args, **kwargs)
        
        api_key = request.headers.get('X-API-Key')
        if not api_key or api_key != API_KEY:
            return jsonify({"error": "Invalid or missing API key"}), 401
        
        return f(*args, **kwargs)
    return decorated_function


@app.route('/')
def index():
    """Serve the main HTML page (to be created later)"""
    return send_from_directory('static', 'index.html')


@app.route('/api/v1/response', methods=['POST'])
@require_api_key
def get_response():
    """
    Query Ollama with a user prompt and return the response.
    Expected JSON body:
    {
        "prompt": "user prompt text",
        "model": "model name",
        "context": [] (optional list of previous messages)
    }
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400
        
        prompt = data.get('prompt')
        model = data.get('model')
        context_messages = data.get('context', [])
        
        if not prompt:
            return jsonify({"error": "Missing 'prompt' field"}), 400
        
        if not model:
            return jsonify({"error": "Missing 'model' field"}), 400
        
        # Build messages array with context
        messages = []
        
        # Add context messages (last 3 messages from conversation history)
        if context_messages and isinstance(context_messages, list):
            for msg in context_messages:
                messages.append({
                    'role': msg.get('role', 'user'),
                    'content': msg.get('content', '')
                })
        
        # Add current user prompt
        messages.append({
            'role': 'user',
            'content': prompt
        })
        
        # Query Ollama with full conversation context
        response = ollama.chat(
            model=model,
            messages=messages
        )
        
        return jsonify({
            "response": response['message']['content'],
            "model": model
        }), 200
        
    except BadRequest:
        return jsonify({"error": "Invalid JSON data provided"}), 400
    except ollama.ResponseError as e:
        return jsonify({"error": f"Ollama error: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"error": f"Server error: {str(e)}"}), 500


@app.route('/api/v1/models', methods=['GET'])
@require_api_key
def get_models():
    """
    Get list of available models from Ollama.
    DEFAULT_MODEL is placed first if it exists.
    """
    try:
        # Get list of models from Ollama
        models_response = ollama.list()
        
        # Extract model names
        models = [model.model for model in models_response.get('models', [])]

        if DEFAULT_MODEL and DEFAULT_MODEL in models:
            models.remove(DEFAULT_MODEL)
            models.insert(0, DEFAULT_MODEL)
        
        return jsonify({
            "models": models,
            "count": len(models)
        }), 200
        
    except ollama.ResponseError as e:
        return jsonify({"error": f"Ollama error: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"error": f"Server error: {str(e)}"}), 500


def run_server():
    """Run the Flask development server"""
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'True').lower() == 'true'
    
    print(f"Starting Flask server on http://localhost:{port}")
    print(f"Ollama host: {OLLAMA_HOST}")
    
    app.run(host='0.0.0.0', port=port, debug=debug)


@app.route('/api/v1/auth-required', methods=['GET'])
def auth_required():
    """Return whether API key authentication is enforced by the server.

    Response JSON:
    { "auth_required": true/false }
    """
    return jsonify({"auth_required": bool(API_KEY)})


if __name__ == "__main__":
    run_server()
