(() => {
    const root = document.documentElement;
    const button = document.querySelector("[data-theme-toggle]");

    if (!button) return;

    const label = button.querySelector("[data-theme-label]");
    const icon = button.querySelector("[data-theme-icon]");
    if (!label || !icon) return;

    function applyTheme(theme) {
        root.dataset.theme = theme;
        const dark = theme === "dark";
        button.setAttribute("aria-pressed", String(dark));
        label.textContent = dark ? "Tema claro" : "Tema escuro";
        icon.textContent = dark ? "☼" : "◐";
        document.querySelector('meta[name="theme-color"]')?.setAttribute(
            "content",
            dark ? "#0c1430" : "#102756"
        );
    }

    let savedTheme = null;
    try {
        savedTheme = localStorage.getItem("tia-silvana-theme");
    } catch (error) {
        console.warn("Não foi possível ler a preferência de tema.", error);
    }
    applyTheme(savedTheme === "dark" ? "dark" : "light");

    button.addEventListener("click", () => {
        const nextTheme = root.dataset.theme === "dark" ? "light" : "dark";
        try {
            localStorage.setItem("tia-silvana-theme", nextTheme);
        } catch (error) {
            console.warn("Não foi possível salvar a preferência de tema.", error);
        }
        applyTheme(nextTheme);
    });
})();
