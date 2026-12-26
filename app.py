import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/genai')
def genai():
    return render_template('genai.html')


@app.route('/api/genai', methods=['POST'])
def genai_chat():
    if not request.is_json:
        return jsonify(error='Send the message as JSON.'), 415

    data = request.get_json()
    messages = data.get('messages') if isinstance(data, dict) else None
    if not isinstance(messages, list) or not messages:
        return jsonify(error='Enter a message before sending.'), 400

    conversation = []
    for message in messages:
        if (
            not isinstance(message, dict)
            or message.get('role') not in ('user', 'assistant')
            or not isinstance(message.get('content'), str)
            or not message['content'].strip()
        ):
            return jsonify(error='The conversation contains an invalid message.'), 400
        conversation.append({
            'role': message['role'],
            'content': message['content'].strip(),
        })

    if conversation[-1]['role'] != 'user':
        return jsonify(error='The last message must be from the user.'), 400

    payload = json.dumps({
        'model': os.environ.get('LM_STUDIO_MODEL', 'llama-3.2-1b-instruct'),
        'messages': conversation,
        'temperature': 0.7,
    }).encode('utf-8')
    lm_request = Request(
        'http://127.0.0.1:1234/v1/chat/completions',
        data=payload,
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    try:
        with urlopen(lm_request, timeout=120) as response:
            result = json.loads(response.read().decode('utf-8'))
    except HTTPError as error:
        return jsonify(error=f'LM Studio returned HTTP {error.code}. Check the server and selected model.'), 502
    except (URLError, TimeoutError):
        return jsonify(error='Could not connect to LM Studio at http://127.0.0.1:1234. Make sure its server is running.'), 503
    except (UnicodeDecodeError, json.JSONDecodeError):
        return jsonify(error='LM Studio returned an invalid response.'), 502

    choices = result.get('choices') if isinstance(result, dict) else None
    if not isinstance(choices, list) or not choices:
        return jsonify(error='LM Studio returned no chat response.'), 502

    response_message = choices[0].get('message') if isinstance(choices[0], dict) else None
    reply = response_message.get('content') if isinstance(response_message, dict) else None
    if not isinstance(reply, str) or not reply.strip():
        return jsonify(error='LM Studio returned an empty chat response.'), 502

    return jsonify(reply=reply.strip())


if __name__ == '__main__':
    # debug=True allows the server to auto-reload when you change code
    app.run(debug=True)