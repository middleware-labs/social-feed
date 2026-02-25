import os
import time
import random
import logging
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("data-generator")

USER_SERVICE = os.getenv("USER_SERVICE_URL", "http://user-service:8081")
POST_SERVICE = os.getenv("POST_SERVICE_URL", "http://post-service:8082")
COMMENT_SERVICE = os.getenv("COMMENT_SERVICE_URL", "http://comment-service:8083")
LIKE_SERVICE = os.getenv("LIKE_SERVICE_URL", "http://like-service:8084")
FEED_SERVICE = os.getenv("FEED_SERVICE_URL", "http://feed-service:8085")
NOTIFICATION_SERVICE = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8086")

INTERVAL = int(os.getenv("GENERATOR_INTERVAL_SEC", "5"))

USERNAMES = [
    "alice", "bob", "charlie", "diana", "eve", "frank",
    "grace", "heidi", "ivan", "judy", "karl", "luna",
    "mike", "nina", "oscar", "pat", "quinn", "rosa",
]

POST_TEMPLATES = [
    "Just deployed my first microservice!",
    "Kubernetes is amazing for container orchestration.",
    "Anyone else working on distributed systems today?",
    "Hot take: Rust is the best language for microservices.",
    "Just finished reading about gRPC vs REST. Thoughts?",
    "Coffee + code = perfect morning.",
    "Debugging a race condition in production... wish me luck.",
    "Finally got my CI/CD pipeline working!",
    "Learning about event-driven architecture with Kafka.",
    "The cloud-native ecosystem is growing so fast.",
    "Observability is not optional anymore.",
    "Shipped a new feature today, feels great!",
    "PostgreSQL vs MySQL -- which do you prefer?",
    "Docker builds are slow, any tips to speed them up?",
    "Just discovered how powerful Redis pub/sub can be.",
]

COMMENT_TEMPLATES = [
    "Great post! Totally agree.",
    "Interesting perspective, thanks for sharing.",
    "I had the same experience recently.",
    "Can you elaborate on that?",
    "This is so relatable!",
    "Nice work, keep it up!",
    "I disagree, but respect your opinion.",
    "Have you tried using a service mesh for this?",
    "Bookmarking this for later.",
    "Love this! Following for more.",
]

created_user_ids: list[str] = []
created_post_ids: list[str] = []


def wait_for_services():
    services = {
        "user-service": USER_SERVICE,
        "post-service": POST_SERVICE,
        "comment-service": COMMENT_SERVICE,
        "like-service": LIKE_SERVICE,
        "feed-service": FEED_SERVICE,
        "notification-service": NOTIFICATION_SERVICE,
    }
    log.info("Waiting for all services to be healthy...")
    for name, url in services.items():
        for attempt in range(60):
            try:
                r = requests.get(f"{url}/health", timeout=3)
                if r.status_code == 200:
                    log.info(f"  {name} is ready")
                    break
            except Exception:
                pass
            time.sleep(2)
        else:
            log.warning(f"  {name} not ready after 120s, continuing anyway")


def create_user():
    username = random.choice(USERNAMES) + str(random.randint(1, 9999))
    try:
        r = requests.post(f"{USER_SERVICE}/users", json={
            "username": username,
            "email": f"{username}@example.com",
            "bio": f"Hi, I'm {username}!",
        }, timeout=5)
        if r.status_code == 201:
            user = r.json()
            uid = str(user.get("id", ""))
            created_user_ids.append(uid)
            log.info(f"Created user: {username} (id={uid})")
            return uid
    except Exception as e:
        log.error(f"Failed to create user: {e}")
    return None


def create_post(user_id: str):
    content = random.choice(POST_TEMPLATES)
    try:
        r = requests.post(f"{POST_SERVICE}/posts", json={
            "user_id": user_id,
            "content": content,
        }, timeout=5)
        if r.status_code == 201:
            post = r.json()
            pid = str(post.get("id", ""))
            created_post_ids.append(pid)
            log.info(f"Created post by user {user_id}: \"{content[:40]}...\" (id={pid})")
            return pid
    except Exception as e:
        log.error(f"Failed to create post: {e}")
    return None


def create_comment(post_id: str, user_id: str):
    content = random.choice(COMMENT_TEMPLATES)
    try:
        r = requests.post(f"{COMMENT_SERVICE}/comments", json={
            "post_id": post_id,
            "user_id": user_id,
            "content": content,
        }, timeout=5)
        if r.status_code == 201:
            log.info(f"User {user_id} commented on post {post_id}: \"{content[:30]}...\"")
    except Exception as e:
        log.error(f"Failed to create comment: {e}")


def like_post(post_id: str, user_id: str):
    try:
        r = requests.post(f"{LIKE_SERVICE}/likes", json={
            "post_id": post_id,
            "user_id": user_id,
        }, timeout=5)
        if r.status_code == 201:
            log.info(f"User {user_id} liked post {post_id}")
    except Exception as e:
        log.error(f"Failed to like post: {e}")


def send_notification(user_id: str, notif_type: str, message: str):
    try:
        r = requests.post(f"{NOTIFICATION_SERVICE}/notifications", json={
            "UserId": user_id,
            "Type": notif_type,
            "Message": message,
        }, timeout=5)
        if r.status_code == 201:
            log.info(f"Sent {notif_type} notification to user {user_id}")
    except Exception as e:
        log.error(f"Failed to send notification: {e}")


def fetch_feed(user_id: str | None = None):
    try:
        url = f"{FEED_SERVICE}/feed"
        if user_id:
            url += f"?user_id={user_id}"
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            feed = r.json()
            log.info(f"Fetched feed: {len(feed)} items")
    except Exception as e:
        log.error(f"Failed to fetch feed: {e}")


def run_cycle():
    action = random.choices(
        ["create_user", "create_post", "comment", "like", "feed", "notify"],
        weights=[15, 30, 25, 20, 5, 5],
        k=1,
    )[0]

    if action == "create_user" or not created_user_ids:
        create_user()

    elif action == "create_post" and created_user_ids:
        uid = random.choice(created_user_ids)
        create_post(uid)

    elif action == "comment" and created_post_ids and created_user_ids:
        pid = random.choice(created_post_ids)
        uid = random.choice(created_user_ids)
        create_comment(pid, uid)

    elif action == "like" and created_post_ids and created_user_ids:
        pid = random.choice(created_post_ids)
        uid = random.choice(created_user_ids)
        like_post(pid, uid)

    elif action == "feed":
        uid = random.choice(created_user_ids) if created_user_ids else None
        fetch_feed(uid)

    elif action == "notify" and created_user_ids:
        uid = random.choice(created_user_ids)
        send_notification(uid, "social", f"You have new activity on your post!")


def main():
    log.info("=== Social Feed Data Generator ===")
    log.info(f"Interval: {INTERVAL}s between actions")
    wait_for_services()

    log.info("Seeding initial data...")
    for _ in range(5):
        create_user()
    for uid in created_user_ids[:5]:
        create_post(uid)

    log.info("Starting continuous traffic generation...")
    while True:
        try:
            run_cycle()
        except Exception as e:
            log.error(f"Cycle error: {e}")
        time.sleep(INTERVAL + random.uniform(-1, 1))


if __name__ == "__main__":
    main()
