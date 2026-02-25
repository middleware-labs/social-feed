using System.Collections.Concurrent;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("NOTIFICATION_SERVICE_PORT") ?? "8086";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}");

var app = builder.Build();

var notifications = new ConcurrentDictionary<string, List<Notification>>();

app.MapGet("/health", () => Results.Ok(new { status = "ok", service = "notification-service" }));

app.MapGet("/notifications/{userId}", (string userId) =>
{
    if (notifications.TryGetValue(userId, out var userNotifs))
        return Results.Ok(userNotifs.OrderByDescending(n => n.CreatedAt).Take(50));
    return Results.Ok(Array.Empty<Notification>());
});

app.MapPost("/notifications", (NotificationRequest req) =>
{
    var notif = new Notification(
        Guid.NewGuid().ToString(),
        req.UserId,
        req.Type,
        req.Message,
        false,
        DateTime.UtcNow.ToString("o")
    );

    notifications.AddOrUpdate(
        req.UserId,
        _ => new List<Notification> { notif },
        (_, list) => { list.Add(notif); return list; }
    );

    return Results.Created($"/notifications/{notif.Id}", notif);
});

app.MapPost("/notifications/{id}/read", (string id) =>
{
    foreach (var pair in notifications)
    {
        var notif = pair.Value.FirstOrDefault(n => n.Id == id);
        if (notif != null)
        {
            var idx = pair.Value.IndexOf(notif);
            pair.Value[idx] = notif with { Read = true };
            return Results.Ok(pair.Value[idx]);
        }
    }
    return Results.NotFound(new { error = "not found" });
});

app.Run();

record Notification(string Id, string UserId, string Type, string Message, bool Read, string CreatedAt);
record NotificationRequest(string UserId, string Type, string Message);
