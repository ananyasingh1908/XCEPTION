const express = require('express');
const cors = require('cors');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 5000;

app.use(cors());
app.use(express.json());

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'GuardianPulse Backend' });
});

app.listen(PORT, () => {
  console.log(`Backend server running on port ${PORT}`);
});
