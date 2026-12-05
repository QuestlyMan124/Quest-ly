document.addEventListener("DOMContentLoaded", () => {
    const category = document.querySelector("#id_category");
    const carType = document.querySelector("#id_car_type");
    const racingSettings = carType && carType.closest("fieldset");
    if (!category || !racingSettings) return;

    const updateRacingSettings = () => {
        racingSettings.hidden = category.value !== "racing";
    };
    category.addEventListener("change", updateRacingSettings);
    updateRacingSettings();
});
