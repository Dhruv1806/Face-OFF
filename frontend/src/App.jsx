import React, { useState, useRef } from 'react';
import axios from 'axios';
import './App.css';

const API_URL = 'http://localhost:8000';

function App() {
  const [file, setFile] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [frameUrl, setFrameUrl] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState('');
  const [numSubjects, setNumSubjects] = useState(1);
  const [subjects, setSubjects] = useState([]);
  const [currentSubject, setCurrentSubject] = useState(0);
  const [step, setStep] = useState('upload'); // upload, select, effect
  const [selectedEffect, setSelectedEffect] = useState('blur');
  const [progress, setProgress] = useState(0);
  const [progressMessage, setProgressMessage] = useState('');
  const [ws, setWs] = useState(null);

  const imageRef = useRef(null);
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 });

  const effects = [
    { id: 'blur', name: 'Blur', icon: '●', description: 'Gaussian blur effect' },
    { id: 'pixelate', name: 'Pixelate', icon: '▪', description: 'Pixelation effect' },
    { id: 'cartoonify', name: 'Cartoonify', icon: '◆', description: 'Anime-style transformation' },
  ];

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      setFile(selectedFile);
      setMessage('');
      setSubjects([]);
      setCurrentSubject(0);
      setFrameUrl(null);
      setStep('upload');
    }
  };

  const handleUpload = async () => {
    if (!file) {
      alert('Please select a video file first!');
      return;
    }

    setUploading(true);
    setMessage('Uploading video...');

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await axios.post(`${API_URL}/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      });

      const newJobId = response.data.job_id;
      setJobId(newJobId);
      setMessage('Video uploaded! Loading first frame...');

      const frameResponse = await axios.get(`${API_URL}/frame/${newJobId}`, {
        responseType: 'blob'
      });

      const frameBlob = new Blob([frameResponse.data], { type: 'image/jpeg' });
      const frameObjectUrl = URL.createObjectURL(frameBlob);
      setFrameUrl(frameObjectUrl);

      setSubjects(Array(numSubjects).fill(null).map(() => []));
      setCurrentSubject(0);
      setStep('select');

      setMessage(`✅ Upload successful! Now select 2 points for Subject 1 of ${numSubjects}`);
    } catch (error) {
      setMessage('Upload failed: ' + error.message);
    }

    setUploading(false);
  };

  const handleImageLoad = () => {
    if (imageRef.current) {
      setImageSize({
        width: imageRef.current.naturalWidth,
        height: imageRef.current.naturalHeight
      });
    }
  };

  const handleImageClick = (e) => {
    if (step !== 'select') return;

    const currentPoints = subjects[currentSubject];

    if (currentPoints.length >= 2) {
      return;
    }

    const rect = imageRef.current.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * imageSize.width;
    const y = ((e.clientY - rect.top) / rect.height) * imageSize.height;

    const newPoint = [Math.round(x), Math.round(y)];
    const updatedSubjects = [...subjects];
    updatedSubjects[currentSubject] = [...currentPoints, newPoint];
    setSubjects(updatedSubjects);

    if (updatedSubjects[currentSubject].length === 1) {
      setMessage(`✅ Point 1 selected for Subject ${currentSubject + 1}! Click one more point.`);
    } else if (updatedSubjects[currentSubject].length === 2) {
      if (currentSubject < numSubjects - 1) {
        setMessage(`✅ Subject ${currentSubject + 1} complete! Click "Next Subject" to continue.`);
      } else {
        setMessage(`✅ All ${numSubjects} subjects selected! Click "Next: Choose Effect".`);
      }
    }
  };

  const handleNextSubject = () => {
    if (subjects[currentSubject].length === 2) {
      setCurrentSubject(currentSubject + 1);
      setMessage(`Now select 2 points for Subject ${currentSubject + 2} of ${numSubjects}`);
    }
  };

  const handleReset = () => {
    setSubjects(Array(numSubjects).fill(null).map(() => []));
    setCurrentSubject(0);
    setMessage(`Reset! Select 2 points for Subject 1 of ${numSubjects}`);
  };

  const handleGoToEffect = () => {
    setStep('effect');
    setMessage('Choose an anonymization effect for the background');
  };
  const handleProcess = async () => {
    if (!jobId || !allSubjectsComplete || !selectedEffect) {
      alert('Please complete all steps before processing!');
      return;
    }

    setStep('processing');
    setMessage('Starting video processing...');
    setProgress(0);
    setProgressMessage('Initializing...');

    // Extract hostname from API_URL to create WS URL
    const wsUrl = API_URL.replace('http', 'ws') + `/ws/${jobId}`;
    const websocket = new WebSocket(wsUrl);

    websocket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.progress !== undefined) {
          if (data.progress === -1) {
            setStep('error');
            setMessage(`Processing failed: ${data.message}`);
            websocket.close();
          } else {
            setProgress(data.progress);
            setProgressMessage(data.message);
          }
        }
      } catch (e) {
        console.error("Error parsing websocket message", e);
      }
    };

    websocket.onerror = (error) => {
      console.error("WebSocket error", error);
    };

    setWs(websocket);

    try {
      // Send subjects as JSON in the request body, not URL params
      const response = await axios.post(
        `${API_URL}/process/${jobId}`,
        {
          effect: selectedEffect,
          subjects: subjects
        }
      );

      if (response.data.status === 'completed') {
        setProgress(100);
        setProgressMessage('Processing completed!');
        setTimeout(() => {
          setStep('completed');
          setMessage('Video processing completed! You can now download your video.');
          if (websocket.readyState === WebSocket.OPEN) {
            websocket.close();
          }
        }, 1000);
      } else if (response.data.status === 'error') {
        setStep('error');
        setMessage(`Processing failed: ${response.data.error}`);
        if (websocket.readyState === WebSocket.OPEN) {
          websocket.close();
        }
      }
    } catch (error) {
      setStep('error');
      setMessage('Processing failed: ' + error.message);
    }
  };
  const handleBackToSelect = () => {
    setStep('select');
    setMessage(`Edit points. Currently ${subjects.filter(s => s.length === 2).length}/${numSubjects} subjects selected.`);
  };

  const allSubjectsComplete = subjects.every(s => s.length === 2);
  const allPoints = subjects.flat();

  return (
    <div className="app">
      <div className="container">
        <div className="header">
          <h1>🎭 FaceOff</h1>
          <p>Video Privacy Protection System</p>
        </div>

        {/* Step Indicator */}
        <div className="steps">
          <div className={`step ${step === 'upload' ? 'active' : step !== 'upload' ? 'complete' : ''}`}>
            <span className="step-number">1</span>
            <span className="step-label">Upload</span>
          </div>
          <div className={`step ${step === 'select' ? 'active' : step === 'effect' ? 'complete' : ''}`}>
            <span className="step-number">2</span>
            <span className="step-label">Select</span>
          </div>
          <div className={`step ${step === 'effect' ? 'active' : ''}`}>
            <span className="step-number">3</span>
            <span className="step-label">Effect</span>
          </div>
        </div>

        <div className="card">
          {/* UPLOAD STEP */}
          {step === 'upload' && (
            <>
              <h2>Upload Your Video</h2>
              <p>Select a video file to process</p>

              <div className="subject-selector">
                <label>
                  <strong>Number of subjects to keep clear:</strong>
                </label>
                <div className="number-input">
                  <button
                    onClick={() => setNumSubjects(Math.max(1, numSubjects - 1))}
                    className="btn-counter"
                  >
                    -
                  </button>
                  <span className="number-display">{numSubjects}</span>
                  <button
                    onClick={() => setNumSubjects(Math.min(5, numSubjects + 1))}
                    className="btn-counter"
                  >
                    +
                  </button>
                </div>
                <p className="help-text">You can select 1-5 subjects (2 points each)</p>
              </div>

              <div className="upload-section">
                <input
                  type="file"
                  accept="video/*"
                  onChange={handleFileChange}
                  id="file-input"
                  style={{ display: 'none' }}
                />
                <label htmlFor="file-input" className="btn-secondary">
                  📁 Choose Video File
                </label>

                {file && (
                  <div className="file-info">
                    Selected: <strong>{file.name}</strong>
                  </div>
                )}

                <button
                  className="btn-primary"
                  onClick={handleUpload}
                  disabled={!file || uploading}
                >
                  {uploading ? '⏳ Uploading...' : '📤 Upload Video'}
                </button>
              </div>
            </>
          )}

          {/* SELECT STEP */}
          {step === 'select' && frameUrl && (
            <>
              <div className="subject-progress">
                <h3>Select Subjects ({subjects.filter(s => s.length === 2).length}/{numSubjects} complete)</h3>
                <div className="subject-indicators">
                  {subjects.map((subject, idx) => (
                    <div
                      key={idx}
                      className={`subject-indicator ${idx === currentSubject ? 'active' : ''} ${subject.length === 2 ? 'complete' : ''}`}
                    >
                      Subject {idx + 1} {subject.length === 2 ? '✅' : `(${subject.length}/2)`}
                    </div>
                  ))}
                </div>
              </div>

              <div className="frame-container">
                <img
                  ref={imageRef}
                  src={frameUrl}
                  alt="First frame"
                  className="frame-image"
                  onClick={handleImageClick}
                  onLoad={handleImageLoad}
                />
                {allPoints.map((point, idx) => {
                  const rect = imageRef.current?.getBoundingClientRect();
                  if (!rect) return null;

                  let subjectIdx = 0;
                  let pointInSubject = idx;
                  for (let i = 0; i < subjects.length; i++) {
                    if (pointInSubject < subjects[i].length) {
                      subjectIdx = i;
                      break;
                    }
                    pointInSubject -= subjects[i].length;
                  }

                  const colors = ['#10b981', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6'];

                  return (
                    <div
                      key={idx}
                      className="point-marker"
                      style={{
                        left: `${(point[0] / imageSize.width) * 100}%`,
                        top: `${(point[1] / imageSize.height) * 100}%`,
                        background: colors[subjectIdx]
                      }}
                    >
                      S{subjectIdx + 1}
                    </div>
                  );
                })}
              </div>

              <div className="action-buttons">
                {currentSubject < numSubjects - 1 && subjects[currentSubject].length === 2 && (
                  <button className="btn-primary" onClick={handleNextSubject}>
                    ➡️ Next Subject
                  </button>
                )}

                <button className="btn-secondary" onClick={handleReset}>
                  🔄 Reset Points
                </button>

                {allSubjectsComplete && (
                  <button className="btn-success" onClick={handleGoToEffect}>
                    🚀 Next: Choose Effect
                  </button>
                )}
              </div>
            </>
          )}

          {/* EFFECT STEP */}
          {step === 'effect' && (
            <>
              <h2>Choose Background Effect</h2>
              <p>Select how you want to anonymize the background</p>

              <div className="effects-grid">
                {effects.map((effect) => (
                  <div
                    key={effect.id}
                    className={`effect-card ${selectedEffect === effect.id ? 'selected' : ''}`}
                    onClick={() => setSelectedEffect(effect.id)}
                  >
                    <div className="effect-icon">{effect.icon}</div>
                    <h3>{effect.name}</h3>
                    <p>{effect.description}</p>
                  </div>
                ))}
              </div>

              <div className="action-buttons">
                <button className="btn-secondary" onClick={handleBackToSelect}>
                  ⬅️ Back to Selection
                </button>

                <button className="btn-success" onClick={handleProcess}>
                  Start Processing
                </button>
              </div>
            </>
          )}
          {/* PROCESSING STEP */}
          {step === 'processing' && (
            <>
              <h2>Processing Video</h2>
              <p>Please wait while we process your video...</p>

              <div className="processing-animation">
                <div className="spinner"></div>
                <h3>{progressMessage || 'Processing in progress'}</h3>

                {/* Progress Bar Container */}
                <div className="progress-container" style={{
                  width: '100%',
                  maxWidth: '400px',
                  height: '24px',
                  backgroundColor: 'var(--bg-tertiary)',
                  borderRadius: '12px',
                  overflow: 'hidden',
                  margin: '20px auto',
                  border: '1px solid var(--border)'
                }}>
                  {/* Progress Fill */}
                  <div className="progress-fill" style={{
                    width: `${progress}%`,
                    height: '100%',
                    backgroundColor: 'var(--primary)',
                    transition: 'width 0.3s ease-in-out',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: 'white',
                    fontSize: '0.75rem',
                    fontWeight: 'bold'
                  }}>
                    {progress > 5 ? `${progress}%` : ''}
                  </div>
                </div>

                <p>This may take several minutes depending on video length</p>
              </div>
            </>
          )}

          {/* COMPLETED STEP */}
          {step === 'completed' && (
            <>
              <h2>Processing Complete!</h2>
              <p>Your video has been successfully processed</p>

              <div className="success-animation">
                <div className="success-icon">✓</div>
                <h3>Video Ready for Download</h3>
              </div>

              <div className="action-buttons">
                <button className="btn-success" onClick={() => window.open(`${API_URL}/download/${jobId}`, '_blank')}>
                  Download Video
                </button>

                <button className="btn-secondary" onClick={() => {
                  setFile(null);
                  setJobId(null);
                  setFrameUrl(null);
                  setSubjects([]);
                  setCurrentSubject(0);
                  setStep('upload');
                  setSelectedEffect('blur');
                  setMessage('');
                  setProgress(0);
                  setProgressMessage('');
                  if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.close();
                  }
                }}>
                  Process Another Video
                </button>
              </div>
            </>
          )}
          {/* ERROR STEP */}
          {step === 'error' && (
            <>
              <h2>Processing Error</h2>
              <p>An error occurred during processing</p>

              <div className="error-animation">
                <div className="error-icon">✕</div>
                <h3>Processing Failed</h3>
              </div>

              <div className="action-buttons">
                <button className="btn-primary" onClick={() => setStep('effect')}>
                  Try Again
                </button>

                <button className="btn-secondary" onClick={() => {
                  setFile(null);
                  setJobId(null);
                  setFrameUrl(null);
                  setSubjects([]);
                  setCurrentSubject(0);
                  setStep('upload');
                  setSelectedEffect('blur');
                  setMessage('');
                  setProgress(0);
                  setProgressMessage('');
                  if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.close();
                  }
                }}>
                  Start Over
                </button>
              </div>
            </>
          )}
          {message && (
            <div className="message">
              {message}
            </div>
          )}
        </div>

        <div className="features">
          <div className="feature">
            <div className="icon">1</div>
            <h3>Upload Video</h3>
            <p>Upload your video evidence</p>
          </div>
          <div className="feature">
            <div className="icon">2</div>
            <h3>Select Subjects</h3>
            <p>Mark subjects to keep clear</p>
          </div>
          <div className="feature">
            <div className="icon">3</div>
            <h3>Apply Effect</h3>
            <p>Choose anonymization style</p>
          </div>
          <div className="feature">
            <div className="icon">4</div>
            <h3>Download</h3>
            <p>Get processed video</p>
          </div>
        </div>
      </div>
    </div>
  );
}



export default App;