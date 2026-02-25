use axum::{
    extract::{Path, State},
    http::StatusCode,
    response::Json,
    routing::{get, post},
    Router,
};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::{Arc, RwLock};

#[derive(Clone, Serialize, Deserialize)]
struct Like {
    id: String,
    post_id: String,
    user_id: String,
    created_at: String,
}

#[derive(Deserialize)]
struct LikeRequest {
    post_id: String,
    user_id: String,
}

#[derive(Serialize)]
struct LikeCount {
    post_id: String,
    count: usize,
}

#[derive(Serialize)]
struct Health {
    status: String,
    service: String,
}

type AppState = Arc<RwLock<HashMap<String, Vec<Like>>>>;

#[tokio::main]
async fn main() {
    let port = std::env::var("LIKE_SERVICE_PORT").unwrap_or_else(|_| "8084".to_string());
    let state: AppState = Arc::new(RwLock::new(HashMap::new()));

    let app = Router::new()
        .route("/health", get(health))
        .route("/likes", post(create_like))
        .route("/likes/{post_id}", get(get_likes))
        .with_state(state);

    let addr = format!("0.0.0.0:{}", port);
    println!("Like service listening on {}", addr);
    let listener = tokio::net::TcpListener::bind(&addr).await.unwrap();
    axum::serve(listener, app).await.unwrap();
}

async fn health() -> Json<Health> {
    Json(Health {
        status: "ok".to_string(),
        service: "like-service".to_string(),
    })
}

async fn create_like(
    State(state): State<AppState>,
    Json(body): Json<LikeRequest>,
) -> (StatusCode, Json<Like>) {
    let like = Like {
        id: uuid::Uuid::new_v4().to_string(),
        post_id: body.post_id.clone(),
        user_id: body.user_id,
        created_at: chrono_now(),
    };

    let mut store = state.write().unwrap();
    store
        .entry(body.post_id)
        .or_insert_with(Vec::new)
        .push(like.clone());

    (StatusCode::CREATED, Json(like))
}

async fn get_likes(
    State(state): State<AppState>,
    Path(post_id): Path<String>,
) -> Json<LikeCount> {
    let store = state.read().unwrap();
    let count = store.get(&post_id).map(|v| v.len()).unwrap_or(0);
    Json(LikeCount { post_id, count })
}

fn chrono_now() -> String {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    format!("{}", now)
}
