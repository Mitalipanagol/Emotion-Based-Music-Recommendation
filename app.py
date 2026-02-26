from flask import Flask, render_template, Response, jsonify, request
import gunicorn
from camera import *
import os
from werkzeug.utils import secure_filename
import base64

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

headings = ("Name","Album","Artist")
df1 = music_rec()
df1 = df1.head(15)
current_emotion = "Neutral"
current_accuracy = 0.0
all_emotion_scores = {}
@app.route('/')
def index():
    print(df1.to_json(orient='records'))
    return render_template('index.html', headings=headings, data=df1,
                         emotion=current_emotion, accuracy=current_accuracy,
                         all_scores=all_emotion_scores)

def gen(camera):
    while True:
        global df1
        frame, df1 = camera.get_frame()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')

@app.route('/video_feed')
def video_feed():
    return Response(gen(VideoCamera()),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/t')
def gen_table():
    return df1.to_json(orient='records')

@app.route('/upload', methods=['POST'])
def upload_file():
    global df1, current_emotion, current_accuracy, all_emotion_scores

    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # Process the image
        emotion, accuracy, img_bytes, recommendations, all_scores = process_uploaded_image(filepath)

        if emotion is None:
            return jsonify({'error': 'No face detected in the image. Please upload an image with a clear face.'}), 400

        # Update global variables
        current_emotion = emotion
        current_accuracy = accuracy
        all_emotion_scores = all_scores
        df1 = recommendations

        # Convert image to base64 for sending to frontend
        img_base64 = base64.b64encode(img_bytes).decode('utf-8')

        return jsonify({
            'emotion': emotion,
            'accuracy': round(accuracy, 2),
            'all_scores': all_scores,
            'image': img_base64,
            'recommendations': recommendations.to_dict('records')
        })

    return jsonify({'error': 'Invalid file type. Please upload an image (png, jpg, jpeg, gif)'}), 400

@app.route('/get_emotion_data')
def get_emotion_data():
    return jsonify({
        'emotion': current_emotion,
        'accuracy': round(current_accuracy, 2),
        'all_scores': all_emotion_scores
    })

if __name__ == '__main__':
    app.debug = True
    app.run()
