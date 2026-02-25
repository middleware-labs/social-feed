package com.socialfeed;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestTemplate;

import java.util.*;

@SpringBootApplication
@RestController
public class FeedService {

    private final RestTemplate restTemplate = new RestTemplate();

    private final String postServiceUrl = System.getenv("POST_SERVICE_URL") != null
            ? System.getenv("POST_SERVICE_URL") : "http://post-service:8082";
    private final String commentServiceUrl = System.getenv("COMMENT_SERVICE_URL") != null
            ? System.getenv("COMMENT_SERVICE_URL") : "http://comment-service:8083";
    private final String likeServiceUrl = System.getenv("LIKE_SERVICE_URL") != null
            ? System.getenv("LIKE_SERVICE_URL") : "http://like-service:8084";

    public static void main(String[] args) {
        SpringApplication.run(FeedService.class, args);
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "service", "feed-service");
    }

    @GetMapping("/feed")
    public ResponseEntity<?> getFeed(@RequestParam(required = false) String user_id) {
        try {
            String postsUrl = user_id != null
                    ? postServiceUrl + "/posts?user_id=" + user_id
                    : postServiceUrl + "/posts";

            Object[] posts = restTemplate.getForObject(postsUrl, Object[].class);
            if (posts == null) posts = new Object[0];

            List<Map<String, Object>> feed = new ArrayList<>();
            for (Object post : posts) {
                @SuppressWarnings("unchecked")
                Map<String, Object> postMap = (Map<String, Object>) post;
                Map<String, Object> feedItem = new HashMap<>(postMap);

                String postId = String.valueOf(postMap.get("id"));
                try {
                    Object[] comments = restTemplate.getForObject(
                            commentServiceUrl + "/comments?post_id=" + postId, Object[].class);
                    feedItem.put("comments", comments != null ? comments : new Object[0]);
                } catch (Exception e) {
                    feedItem.put("comments", List.of());
                }

                try {
                    Object likes = restTemplate.getForObject(
                            likeServiceUrl + "/likes/" + postId, Object.class);
                    feedItem.put("likes", likes);
                } catch (Exception e) {
                    feedItem.put("likes", Map.of("count", 0));
                }

                feed.add(feedItem);
            }

            return ResponseEntity.ok(feed);
        } catch (Exception e) {
            return ResponseEntity.status(503).body(Map.of(
                    "error", "Could not assemble feed",
                    "detail", e.getMessage() != null ? e.getMessage() : "unknown"
            ));
        }
    }
}
