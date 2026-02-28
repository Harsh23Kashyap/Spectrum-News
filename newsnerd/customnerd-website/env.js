(function () {
    const isLocalHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
    const localDefaultApi = "http://127.0.0.1:8000";
    const storedOverride = (window.localStorage.getItem("NEWSNERD_API_URL") || "").trim();
    const explicitOverride = (window.NEWSNERD_API_URL || "").trim();

    // Production default; update if your Render URL differs.
    const productionDefaultApi = "https://newsnerd-backend.onrender.com";

    // In production, pin to the deployed backend URL to avoid stale browser overrides
    // from previous local/dev sessions causing blank or stuck UI.
    if (isLocalHost) {
        window.NEWSNERD_API_URL = explicitOverride || storedOverride || localDefaultApi;
    } else {
        window.NEWSNERD_API_URL = productionDefaultApi;
        try {
            window.localStorage.removeItem("NEWSNERD_API_URL");
        } catch (e) {
            // ignore storage cleanup failures
        }
    }

    window.env = {
        API_URL: window.NEWSNERD_API_URL,
        EMAILJS_PUBLIC_KEY: "gFmPbcjw7xdJQHdak",
        EMAILJS_SERVICE_ID: "service_customnerd",
        EMAILJS_TEMPLATE_ID: "contact_form",
    };
})();
