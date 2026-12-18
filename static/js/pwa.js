(() => {
    const installButton = document.querySelector("[data-install-app]");
    let installPrompt;

    if ("serviceWorker" in navigator) {
        window.addEventListener("load", () => {
            navigator.serviceWorker.register("/service-worker.js", {
                updateViaCache: "none",
            }).catch((error) => {
                console.error("Não foi possível registrar o service worker:", error);
            });
        });
    }

    if (!installButton) return;

    window.addEventListener("beforeinstallprompt", (event) => {
        event.preventDefault();
        installPrompt = event;
        installButton.hidden = false;
    });

    installButton.addEventListener("click", async () => {
        if (!installPrompt) return;

        try {
            await installPrompt.prompt();
            installPrompt = null;
            installButton.hidden = true;
        } catch (error) {
            console.error("Não foi possível abrir a instalação do app:", error);
        }
    });

    window.addEventListener("appinstalled", () => {
        installPrompt = null;
        installButton.hidden = true;
    });
})();
