function startOrder(type) {
    fetch("/pos/start-order/", {
        method: "POST",
        headers: {
            "X-CSRFToken": csrftoken,
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ order_type: type })
    })
    .then(res => res.json())
    .then(data => {
        window.location.href = data.redirect_url;
    });
}