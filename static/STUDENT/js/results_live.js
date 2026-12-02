
document.addEventListener("DOMContentLoaded", function () {

    const resultsContainer = document.getElementById("resultsLiveContent");

    if (!resultsContainer) return;

    const liveUrl = resultsContainer.dataset.liveUrl;

    // Only admins have a live results URL
    if (!liveUrl) return;

    async function updateResults() {

        try {
            const url = new URL(liveUrl, window.location.origin);

            const params = new URLSearchParams(window.location.search);
            const position = params.get("position");

            if (position) {
                url.searchParams.set("position", position);
            }

            const response = await fetch(url, {
                method: "GET",
                headers: {
                    "X-Requested-With": "XMLHttpRequest"
                },
                credentials: "same-origin"
            });

            if (!response.ok) return;

            const data = await response.json();

            if (data.success) {
                resultsContainer.innerHTML = data.html;
            }

        } catch (error) {
            console.error("Unable to update election results:", error);
        }
    }

    // Check for updated votes every 3 seconds
    setInterval(updateResults, 3000);

});
