document.addEventListener("DOMContentLoaded", () => {
    const slider = document.querySelector("#id_streak_days");
    if (!slider) {
        return;
    }

    const value = document.createElement("output");
    value.htmlFor = slider.id;
    value.setAttribute("aria-live", "polite");
    slider.insertAdjacentElement("afterend", value);

    const updateValue = () => {
        const days = Number(slider.value);
        value.textContent = `${days} day${days === 1 ? "" : "s"}`;
    };

    slider.addEventListener("input", updateValue);
    updateValue();
});
