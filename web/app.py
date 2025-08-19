import os
import subprocess
import datetime
from flask import Flask, request, render_template, send_from_directory, flash, redirect, url_for
from urllib.parse import urlparse

app = Flask(__name__)
app.secret_key = 'supersecretkey'
DOWNLOAD_FOLDER = 'downloads'

# Get the absolute path to the yt-dlp executable
YTDLP_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'yt-dlp.sh'))

if not os.path.exists(DOWNLOAD_FOLDER):
    os.makedirs(DOWNLOAD_FOLDER)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def download():
    video_url = request.form['url']
    format_choice = request.form['format']
    use_cookies = 'cookies' in request.form

    if not video_url:
        flash('Please enter a video URL')
        return redirect(url_for('index'))

    try:
        # Validate URL
        parsed_url = urlparse(video_url)
        if not all([parsed_url.scheme, parsed_url.netloc]):
            flash('Invalid URL')
            return redirect(url_for('index'))

        # Define a temporary output template
        temp_output_template = os.path.join(DOWNLOAD_FOLDER, '%(title)s.%(ext)s')
        
        command = [
            YTDLP_PATH,
            '--no-playlist',
            '--output', temp_output_template,
        ]

        if use_cookies:
            command.extend(['--cookies-from-browser', 'chrome'])

        if format_choice == 'audio':
            command.extend(['--extract-audio', '--audio-format', 'mp3'])
        elif format_choice == '480p':
            command.extend(['-f', 'bestvideo[height<=480]+bestaudio/best[height<=480]'])
        elif format_choice == '720p':
            command.extend(['-f', 'bestvideo[height<=720]+bestaudio/best[height<=720]'])

        command.append(video_url)

        # Get the original filename yt-dlp would create
        process = subprocess.run(
            command + ['--get-filename'],
            capture_output=True, text=True, check=True
        )
        original_filepath = process.stdout.strip()
        original_filename = os.path.basename(original_filepath)
        
        # Download the video
        subprocess.run(command, check=True, cwd=os.path.dirname(os.path.abspath(__file__)))

        # Create timestamp and new filename
        timestamp = datetime.datetime.now().strftime('%Y%m%d-%H%M')
        new_filename = f"{timestamp}-{original_filename}"
        
        # Rename the file
        original_file_path_in_downloads = os.path.join(DOWNLOAD_FOLDER, original_filename)
        new_file_path_in_downloads = os.path.join(DOWNLOAD_FOLDER, new_filename)
        
        # It's possible the file extension was changed by the audio conversion
        # We need to find the actual downloaded file.
        # A simple way is to find the most recently modified file in the downloads folder.
        list_of_files = [os.path.join(DOWNLOAD_FOLDER, f) for f in os.listdir(DOWNLOAD_FOLDER)]
        if not list_of_files:
            flash('Error: Downloaded file not found.')
            return redirect(url_for('index'))
            
        latest_file = max(list_of_files, key=os.path.getctime)
        
        # Correct the new filename with the actual extension
        _, actual_ext = os.path.splitext(latest_file)
        base_new_filename, _ = os.path.splitext(new_filename)
        final_new_filename = base_new_filename + actual_ext
        final_new_filepath = os.path.join(DOWNLOAD_FOLDER, final_new_filename)

        os.rename(latest_file, final_new_filepath)

        return redirect(url_for('downloaded_file', filename=final_new_filename))

    except subprocess.CalledProcessError as e:
        # Try to provide a more helpful error from yt-dlp's stderr
        error_message = e.stderr.strip() if e.stderr else str(e)
        flash(f'Error downloading video: {error_message}')
        return redirect(url_for('index'))
    except Exception as e:
        flash(f'An error occurred: {e}')
        return redirect(url_for('index'))

@app.route('/downloads/<filename>')
def downloaded_file(filename):
    return send_from_directory(DOWNLOAD_FOLDER, filename, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)