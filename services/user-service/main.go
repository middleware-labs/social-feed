package main

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"sync"
	"time"

	"github.com/gorilla/mux"
	_ "github.com/lib/pq"
)

type User struct {
	ID        string    `json:"id"`
	Username  string    `json:"username"`
	Email     string    `json:"email"`
	Bio       string    `json:"bio"`
	CreatedAt time.Time `json:"created_at"`
}

type UserStore struct {
	mu    sync.RWMutex
	users map[string]User
	seq   int
}

var store = &UserStore{users: make(map[string]User)}
var db *sql.DB

func main() {
	port := getEnv("USER_SERVICE_PORT", "8081")

	if dsn := os.Getenv("DATABASE_URL"); dsn != "" {
		var err error
		db, err = sql.Open("postgres", dsn)
		if err != nil {
			log.Printf("WARN: could not connect to postgres: %v (using in-memory store)", err)
		} else if err = db.Ping(); err != nil {
			log.Printf("WARN: postgres ping failed: %v (using in-memory store)", err)
			db = nil
		} else {
			log.Println("Connected to PostgreSQL")
			initDB()
		}
	}

	r := mux.NewRouter()
	r.HandleFunc("/health", healthHandler).Methods("GET")
	r.HandleFunc("/users", listUsersHandler).Methods("GET")
	r.HandleFunc("/users", createUserHandler).Methods("POST")
	r.HandleFunc("/users/{id}", getUserHandler).Methods("GET")

	log.Printf("User service listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, r))
}

func initDB() {
	_, err := db.Exec(`CREATE TABLE IF NOT EXISTS users (
		id SERIAL PRIMARY KEY,
		username VARCHAR(100) UNIQUE NOT NULL,
		email VARCHAR(200) NOT NULL,
		bio TEXT DEFAULT '',
		created_at TIMESTAMP DEFAULT NOW()
	)`)
	if err != nil {
		log.Printf("WARN: could not create table: %v", err)
	}
}

func healthHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]string{"status": "ok", "service": "user-service"})
}

func listUsersHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")

	if db != nil {
		rows, err := db.Query("SELECT id, username, email, bio, created_at FROM users ORDER BY created_at DESC LIMIT 100")
		if err == nil {
			defer rows.Close()
			var users []User
			for rows.Next() {
				var u User
				rows.Scan(&u.ID, &u.Username, &u.Email, &u.Bio, &u.CreatedAt)
				users = append(users, u)
			}
			json.NewEncoder(w).Encode(users)
			return
		}
	}

	store.mu.RLock()
	defer store.mu.RUnlock()
	users := make([]User, 0, len(store.users))
	for _, u := range store.users {
		users = append(users, u)
	}
	json.NewEncoder(w).Encode(users)
}

func createUserHandler(w http.ResponseWriter, r *http.Request) {
	var u User
	if err := json.NewDecoder(r.Body).Decode(&u); err != nil {
		http.Error(w, `{"error":"invalid json"}`, http.StatusBadRequest)
		return
	}

	if db != nil {
		err := db.QueryRow(
			"INSERT INTO users (username, email, bio) VALUES ($1, $2, $3) RETURNING id, created_at",
			u.Username, u.Email, u.Bio,
		).Scan(&u.ID, &u.CreatedAt)
		if err == nil {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusCreated)
			json.NewEncoder(w).Encode(u)
			return
		}
		log.Printf("DB insert failed: %v", err)
	}

	store.mu.Lock()
	store.seq++
	u.ID = fmt.Sprintf("%d", store.seq)
	u.CreatedAt = time.Now()
	store.users[u.ID] = u
	store.mu.Unlock()

	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusCreated)
	json.NewEncoder(w).Encode(u)
}

func getUserHandler(w http.ResponseWriter, r *http.Request) {
	id := mux.Vars(r)["id"]
	w.Header().Set("Content-Type", "application/json")

	if db != nil {
		var u User
		err := db.QueryRow("SELECT id, username, email, bio, created_at FROM users WHERE id=$1", id).
			Scan(&u.ID, &u.Username, &u.Email, &u.Bio, &u.CreatedAt)
		if err == nil {
			json.NewEncoder(w).Encode(u)
			return
		}
	}

	store.mu.RLock()
	u, ok := store.users[id]
	store.mu.RUnlock()
	if !ok {
		http.Error(w, `{"error":"not found"}`, http.StatusNotFound)
		return
	}
	json.NewEncoder(w).Encode(u)
}

func getEnv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
