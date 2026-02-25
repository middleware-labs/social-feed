const express = require('express');
const { v4: uuidv4 } = require('uuid');

const app = express();
app.use(express.json());

const PORT = process.env.COMMENT_SERVICE_PORT || 8083;
const POST_SERVICE_URL = process.env.POST_SERVICE_URL || 'http://post-service:8082';

const comments = new Map();

let pgPool = null;

async function initDB() {
  try {
    const dsn = process.env.DATABASE_URL;
    if (!dsn) return;
    const { Pool } = require('pg');
    pgPool = new Pool({ connectionString: dsn });
    await pgPool.query(`
      CREATE TABLE IF NOT EXISTS comments (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        post_id VARCHAR(200) NOT NULL,
        user_id VARCHAR(100) NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT NOW()
      )
    `);
    console.log('Connected to PostgreSQL');
  } catch (err) {
    console.warn('PostgreSQL not available, using in-memory store:', err.message);
    pgPool = null;
  }
}

app.get('/health', (req, res) => {
  res.json({ status: 'ok', service: 'comment-service' });
});

app.get('/comments', async (req, res) => {
  const { post_id } = req.query;
  try {
    if (pgPool) {
      const query = post_id
        ? { text: 'SELECT * FROM comments WHERE post_id=$1 ORDER BY created_at DESC LIMIT 100', values: [post_id] }
        : { text: 'SELECT * FROM comments ORDER BY created_at DESC LIMIT 100' };
      const result = await pgPool.query(query);
      return res.json(result.rows);
    }
  } catch (err) { /* fall through to in-memory */ }

  let results = [...comments.values()];
  if (post_id) results = results.filter(c => c.post_id === post_id);
  results.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
  res.json(results.slice(0, 100));
});

app.post('/comments', async (req, res) => {
  const { post_id, user_id, content } = req.body;
  if (!post_id || !user_id || !content) {
    return res.status(400).json({ error: 'post_id, user_id, and content are required' });
  }

  try {
    if (pgPool) {
      const result = await pgPool.query(
        'INSERT INTO comments (post_id, user_id, content) VALUES ($1, $2, $3) RETURNING *',
        [post_id, user_id, content]
      );
      return res.status(201).json(result.rows[0]);
    }
  } catch (err) { /* fall through */ }

  const comment = {
    id: uuidv4(),
    post_id,
    user_id,
    content,
    created_at: new Date().toISOString(),
  };
  comments.set(comment.id, comment);
  res.status(201).json(comment);
});

app.get('/comments/:id', async (req, res) => {
  try {
    if (pgPool) {
      const result = await pgPool.query('SELECT * FROM comments WHERE id=$1', [req.params.id]);
      if (result.rows.length > 0) return res.json(result.rows[0]);
      return res.status(404).json({ error: 'not found' });
    }
  } catch (err) { /* fall through */ }

  const comment = comments.get(req.params.id);
  if (!comment) return res.status(404).json({ error: 'not found' });
  res.json(comment);
});

initDB().then(() => {
  app.listen(PORT, () => console.log(`Comment service listening on :${PORT}`));
});
