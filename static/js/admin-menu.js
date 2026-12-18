(() => {
    const menuButton = document.querySelector("[data-admin-menu-toggle]");
    const sidebar = document.querySelector("[data-admin-sidebar]");
    const closeButtons = document.querySelectorAll("[data-admin-menu-close]");

    if (!menuButton || !sidebar || closeButtons.length === 0) return;

    const mobileViewport = window.matchMedia("(max-width: 720px)");

    function setMenuOpen(isOpen, restoreFocus = false) {
        if (isOpen && !mobileViewport.matches) return;

        sidebar.classList.toggle("is-open", isOpen);
        sidebar.inert = mobileViewport.matches && !isOpen;
        if (mobileViewport.matches) {
            sidebar.setAttribute("aria-hidden", String(!isOpen));
        } else {
            sidebar.removeAttribute("aria-hidden");
        }

        menuButton.setAttribute("aria-expanded", String(isOpen));
        menuButton.setAttribute(
            "aria-label",
            isOpen ? "Fechar menu da gestão" : "Abrir menu da gestão",
        );
        document.querySelector(".admin-menu-backdrop").hidden = !isOpen;
        document.body.classList.toggle("admin-menu-open", isOpen);

        if (restoreFocus && mobileViewport.matches) {
            menuButton.focus();
        } else if (isOpen) {
            sidebar.querySelector(".admin-menu-close").focus();
        }
    }

    menuButton.addEventListener("click", () => {
        setMenuOpen(menuButton.getAttribute("aria-expanded") !== "true");
    });

    closeButtons.forEach((button) => {
        button.addEventListener("click", () => setMenuOpen(false, true));
    });

    sidebar.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
            if (mobileViewport.matches) setMenuOpen(false);
        });
    });

    document.addEventListener("keydown", (event) => {
        if (!mobileViewport.matches || !sidebar.classList.contains("is-open")) return;

        if (event.key === "Escape") {
            setMenuOpen(false, true);
            return;
        }

        if (event.key !== "Tab") return;
        const focusableElements = sidebar.querySelectorAll("a[href], button:not([disabled])");
        const firstElement = focusableElements[0];
        const lastElement = focusableElements[focusableElements.length - 1];

        if (event.shiftKey && document.activeElement === firstElement) {
            event.preventDefault();
            lastElement.focus();
        } else if (!event.shiftKey && document.activeElement === lastElement) {
            event.preventDefault();
            firstElement.focus();
        }
    });

    mobileViewport.addEventListener("change", (event) => {
        setMenuOpen(false);
        sidebar.inert = event.matches;
    });

    setMenuOpen(false);
})();
