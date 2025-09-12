const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const faceDataInput = document.getElementById('face_data');

// Start camera
navigator.mediaDevices.getUserMedia({ video: true })
  .then(stream => {
    video.srcObject = stream;
  })
  .catch(err => {
    console.error("Camera error: ", err);
  });

// Capture snapshot
function takeSnapshot() {
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const faceData = canvas.toDataURL('image/png');
  faceDataInput.value = faceData;  // send base64 to Flask
  alert("Face Captured!");
}

function captureFace() {
  if (!faceDataInput.value) {
    alert("Please capture your face before submitting.");
    return false;
  }
  return true;
}
