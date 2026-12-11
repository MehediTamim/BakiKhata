// A live waveform on a canvas while recording, from an AnalyserNode.
export function startMeter(stream, canvas) {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!Context) return () => {};
  const context = new Context();
  const analyser = context.createAnalyser();
  analyser.fftSize = 512;
  context.createMediaStreamSource(stream).connect(analyser);
  const data = new Uint8Array(analyser.fftSize);
  const pen = canvas.getContext("2d");
  let frame = 0;
  const draw = () => {
    analyser.getByteTimeDomainData(data);
    paint(pen, canvas, data);
    frame = requestAnimationFrame(draw);
  };
  draw();
  return () => {
    cancelAnimationFrame(frame);
    context.close().catch(() => {});
    pen.clearRect(0, 0, canvas.width, canvas.height);
  };
}

function paint(pen, canvas, data) {
  const { width, height } = canvas;
  pen.clearRect(0, 0, width, height);
  pen.lineWidth = 2;
  pen.strokeStyle = getComputedStyle(canvas).color;
  pen.beginPath();
  data.forEach((sample, i) => {
    const x = (i / (data.length - 1)) * width;
    const y = (sample / 255) * height;
    if (i === 0) pen.moveTo(x, y); else pen.lineTo(x, y);
  });
  pen.stroke();
}
