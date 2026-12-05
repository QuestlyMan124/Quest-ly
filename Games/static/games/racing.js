(() => {
    const root = document.getElementById("race-game");
    const canvas = document.getElementById("race-canvas");
    const startButton = document.getElementById("race-start");
    if (!root || !canvas || !startButton) return;

    const context = canvas.getContext("2d");
    if (!context) return;

    const carType = root.dataset.carType;
    const car = {
        f1: { color: "#e8443d", downforce: 240 },
        road: { color: "#2879d0", downforce: 95 },
    }[carType] || { color: "#e8443d", downforce: 240 };
    const speedOutput = document.getElementById("race-speed");
    const downforceOutput = document.getElementById("race-downforce");
    const downforceFill = document.getElementById("downforce-fill");
    const timerOutput = document.getElementById("race-timer");
    const passedOutput = document.getElementById("race-passed");
    const status = document.getElementById("race-status");
    const startScreen = document.getElementById("race-start-screen");
    const quiz = document.getElementById("race-quiz");
    const quizForm = document.getElementById("race-quiz-form");
    const feedback = document.getElementById("race-feedback");
    const restartButton = document.getElementById("race-restart");
    const returnToClassLink = document.getElementById("race-return-to-class");
    const keys = new Set();
    const heldControls = new Set();
    const raceDuration = 40;
    const trafficSpacing = 8;
    const traffic = [
        { distance: 4.2, lane: -0.58, color: "#e9a13b" },
        { distance: 5, lane: 0.05, color: "#4790c8" },
        { distance: 5.8, lane: 0.58, color: "#8c70bf" },
        { distance: 6.6, lane: -0.04, color: "#e76558" },
        { distance: 7.4, lane: -0.54, color: "#57a574" },
    ];
    let running = false;
    let finished = false;
    let crashed = false;
    let speed = 0;
    let lateral = 0;
    let remaining = raceDuration;
    let animationFrame = 0;
    let lastFrame = 0;
    let worldDistance = 0;
    let passedCount = 0;

    function drawRoad() {
        const width = canvas.width;
        const height = canvas.height;
        const horizon = height * 0.28;
        const segments = 80;
        const centerAt = (depth) =>
            width / 2 + Math.sin(worldDistance * 0.55 + depth * 3.2) * 65 * depth;
        const yAt = (depth) => horizon + depth * depth * (height - horizon);
        const widthAt = (depth) => 48 + 385 * depth;

        const sky = context.createLinearGradient(0, 0, 0, horizon);
        sky.addColorStop(0, "#8fd0ee");
        sky.addColorStop(1, "#d4edf6");
        context.fillStyle = sky;
        context.fillRect(0, 0, width, horizon);
        context.fillStyle = "#79b95b";
        context.fillRect(0, horizon, width, height - horizon);

        for (let index = 0; index < segments; index += 1) {
            const near = index / segments;
            const far = (index + 1) / segments;
            const nearY = yAt(near);
            const farY = yAt(far);
            const nearCenter = centerAt(near);
            const farCenter = centerAt(far);
            const nearWidth = widthAt(near);
            const farWidth = widthAt(far);
            const stripe = Math.floor(worldDistance * 14 + index / 4) % 2 === 0;

            context.fillStyle = stripe ? "#e8e4d8" : "#6d625a";
            context.beginPath();
            context.moveTo(farCenter - farWidth * 1.14, farY);
            context.lineTo(farCenter + farWidth * 1.14, farY);
            context.lineTo(nearCenter + nearWidth * 1.14, nearY);
            context.lineTo(nearCenter - nearWidth * 1.14, nearY);
            context.closePath();
            context.fill();

            context.fillStyle = "#55585a";
            context.beginPath();
            context.moveTo(farCenter - farWidth, farY);
            context.lineTo(farCenter + farWidth, farY);
            context.lineTo(nearCenter + nearWidth, nearY);
            context.lineTo(nearCenter - nearWidth, nearY);
            context.closePath();
            context.fill();

            if (stripe) {
                context.fillStyle = "#ffffff";
                const dashWidth = Math.max(1, nearWidth * 0.018);
                const dashHeight = Math.max(1, nearY - farY);
                for (const lane of [-1 / 3, 1 / 3]) {
                    const laneNear = nearCenter + nearWidth * lane;
                    const laneFar = farCenter + farWidth * lane;
                    context.beginPath();
                    context.moveTo(laneFar - dashWidth, farY);
                    context.lineTo(laneFar + dashWidth, farY);
                    context.lineTo(laneNear + dashWidth, nearY);
                    context.lineTo(laneNear - dashWidth, nearY);
                    context.closePath();
                    context.fill();
                }
                context.fillStyle = "#f4cf49";
                context.fillRect(nearCenter - nearWidth, nearY, 3, dashHeight);
                context.fillRect(nearCenter + nearWidth - 3, nearY, 3, dashHeight);
            }
        }
    }

    function getTrafficPositions() {
        return traffic
            .map((vehicle) => {
                const distanceAhead =
                    ((vehicle.distance - worldDistance) % trafficSpacing + trafficSpacing)
                    % trafficSpacing;
                const depth = 1 - distanceAhead / trafficSpacing;
                const roadWidth = 48 + 385 * depth;
                const scale = 0.25 + depth * 0.82;
                return {
                    ...vehicle,
                    depth,
                    x: canvas.width / 2
                        + Math.sin(worldDistance * 0.55 + depth * 3.2) * 65 * depth
                        + roadWidth * vehicle.lane,
                    y: canvas.height * 0.28 + depth * depth * canvas.height * 0.72,
                    width: 35 * scale,
                    height: 50 * scale,
                };
            })
            .filter((vehicle) => vehicle.depth > 0.02 && vehicle.depth < 0.97);
    }

    function drawTraffic() {
        const vehicles = getTrafficPositions()
            .sort((first, second) => first.depth - second.depth);
        for (const vehicle of vehicles) {
            const carWidth = vehicle.width;
            const carHeight = vehicle.height;

            context.save();
            context.translate(vehicle.x, vehicle.y);
            context.fillStyle = "rgba(0, 0, 0, 0.26)";
            context.beginPath();
            context.ellipse(0, carHeight * 0.4, carWidth * 0.68, carHeight * 0.15, 0, 0, Math.PI * 2);
            context.fill();
            context.fillStyle = "#27292b";
            context.fillRect(-carWidth * 0.58, -carHeight * 0.28, carWidth * 0.18, carHeight * 0.38);
            context.fillRect(carWidth * 0.4, -carHeight * 0.28, carWidth * 0.18, carHeight * 0.38);
            context.fillStyle = vehicle.color;
            context.beginPath();
            context.moveTo(-carWidth * 0.46, -carHeight * 0.48);
            context.lineTo(carWidth * 0.46, -carHeight * 0.48);
            context.lineTo(carWidth * 0.6, carHeight * 0.28);
            context.lineTo(carWidth * 0.42, carHeight * 0.48);
            context.lineTo(-carWidth * 0.42, carHeight * 0.48);
            context.lineTo(-carWidth * 0.6, carHeight * 0.28);
            context.closePath();
            context.fill();
            context.fillStyle = "#b9dce5";
            context.fillRect(-carWidth * 0.32, -carHeight * 0.27, carWidth * 0.64, carHeight * 0.25);
            context.fillStyle = "#ff594b";
            context.fillRect(-carWidth * 0.47, carHeight * 0.3, carWidth * 0.2, carHeight * 0.1);
            context.fillRect(carWidth * 0.27, carHeight * 0.3, carWidth * 0.2, carHeight * 0.1);
            context.restore();
        }
    }

    function drawCar() {
        const x = canvas.width / 2 + lateral * 245;
        const y = canvas.height * 0.79;
        const carWidth = carType === "road" ? 70 : 57;
        const carHeight = carType === "road" ? 112 : 122;
        context.save();
        context.translate(x, y);
        context.fillStyle = "rgba(0, 0, 0, 0.3)";
        context.beginPath();
        context.ellipse(0, 48, carWidth * 0.8, 14, 0, 0, Math.PI * 2);
        context.fill();

        context.fillStyle = "#202329";
        context.fillRect(-carWidth / 2 - 5, -34, 9, 29);
        context.fillRect(carWidth / 2 - 4, -34, 9, 29);
        context.fillRect(-carWidth / 2 - 5, 27, 9, 29);
        context.fillRect(carWidth / 2 - 4, 27, 9, 29);

        context.fillStyle = car.color;
        context.beginPath();
        if (carType === "road") {
            context.roundRect(-carWidth / 2, -carHeight / 2, carWidth, carHeight, 15);
        } else {
            context.moveTo(0, -carHeight / 2 - 8);
            context.lineTo(carWidth * 0.24, -carHeight / 2 + 18);
            context.lineTo(carWidth * 0.42, -15);
            context.lineTo(carWidth / 2, 24);
            context.lineTo(carWidth * 0.37, carHeight / 2);
            context.lineTo(-carWidth * 0.37, carHeight / 2);
            context.lineTo(-carWidth / 2, 24);
            context.lineTo(-carWidth * 0.42, -15);
            context.lineTo(-carWidth * 0.24, -carHeight / 2 + 18);
        }
        context.closePath();
        context.fill();

        context.fillStyle = "#bde4ef";
        context.beginPath();
        context.ellipse(0, -12, carWidth * 0.3, 22, 0, 0, Math.PI * 2);
        context.fill();
        context.fillStyle = "#ffec8a";
        context.fillRect(-carWidth * 0.34, -carHeight / 2 + 6, 9, 6);
        context.fillRect(carWidth * 0.34 - 9, -carHeight / 2 + 6, 9, 6);
        context.restore();
    }

    function render() {
        drawRoad();
        drawTraffic();
        drawCar();
    }

    function isPressed(...controls) {
        return controls.some((control) => keys.has(control) || heldControls.has(control));
    }

    function updateDashboard() {
        const downforce = Math.round(Math.pow(speed / 180, 2) * car.downforce);
        speedOutput.textContent = String(Math.round(speed));
        downforceOutput.textContent = String(downforce);
        downforceFill.style.width = `${Math.min(100, (downforce / car.downforce) * 100)}%`;
        timerOutput.textContent = `00:${String(Math.ceil(remaining)).padStart(2, "0")}`;
        passedOutput.textContent = String(passedCount);
    }

    function finishRace() {
        running = false;
        finished = true;
        speed = 0;
        status.textContent = "Finish line! Now answer the air-and-downforce question.";
        timerOutput.textContent = "00:00";
        quiz.hidden = false;
        quiz.querySelector("h2").focus();
        cancelAnimationFrame(animationFrame);
    }

    function crashRace() {
        running = false;
        finished = true;
        crashed = true;
        speed = 0;
        status.textContent = "Crash! You hit another car.";
        startScreen.querySelector("h2").textContent = "Crash!";
        startScreen.querySelector("p").textContent =
            "You hit another car. Steer around the traffic and try again.";
        startButton.textContent = "Try again";
        startScreen.hidden = false;
        updateDashboard();
        cancelAnimationFrame(animationFrame);
    }

    function hasHitTraffic() {
        const playerX = canvas.width / 2 + lateral * 245;
        const playerY = canvas.height * 0.79;
        const playerWidth = carType === "road" ? 70 : 57;
        const playerHeight = carType === "road" ? 112 : 122;

        return getTrafficPositions().some((vehicle) =>
            Math.abs(playerX - vehicle.x) < (playerWidth + vehicle.width) * 0.46
            && Math.abs(playerY - vehicle.y) < (playerHeight + vehicle.height) * 0.46
        );
    }

    function frame(timestamp) {
        if (!running) return;
        const delta = Math.min((timestamp - lastFrame) / 1000 || 0, 0.05);
        lastFrame = timestamp;
        remaining = Math.max(0, remaining - delta);

        const accelerating = isPressed("ArrowUp", "w", "W", "accelerate");
        if (accelerating) speed = Math.min(180, speed + 65 * delta);
        else speed = Math.max(0, speed - 16 * delta);
        if (isPressed("ArrowDown", "s", "S", "brake")) speed = Math.max(0, speed - 95 * delta);

        const previousDistance = worldDistance;
        worldDistance += (speed / 180) * delta * 0.9;
        for (const vehicle of traffic) {
            const previousGap =
                ((vehicle.distance - previousDistance) % trafficSpacing + trafficSpacing)
                % trafficSpacing;
            const currentGap =
                ((vehicle.distance - worldDistance) % trafficSpacing + trafficSpacing)
                % trafficSpacing;
            if (currentGap > previousGap && previousGap < 0.6) passedCount += 1;
        }

        const steering = Number(isPressed("ArrowRight", "d", "D", "right"))
            - Number(isPressed("ArrowLeft", "a", "A", "left"));
        lateral = Math.max(-0.93, Math.min(0.93, lateral + steering * delta * (0.5 + speed / 220)));

        render();
        updateDashboard();
        if (hasHitTraffic()) {
            crashRace();
            return;
        }
        if (remaining === 0) {
            finishRace();
            return;
        }
        animationFrame = requestAnimationFrame(frame);
    }

    function startRace() {
        if (running) return;
        cancelAnimationFrame(animationFrame);
        running = true;
        finished = false;
        crashed = false;
        remaining = raceDuration;
        speed = 0;
        lateral = 0;
        worldDistance = 0;
        passedCount = 0;
        lastFrame = performance.now();
        quiz.hidden = true;
        startScreen.hidden = true;
        restartButton.hidden = true;
        feedback.textContent = "";
        if (returnToClassLink) returnToClassLink.hidden = true;
        startScreen.querySelector("h2").textContent = "Ready to race?";
        startScreen.querySelector("p").textContent =
            "Hold W or Go to move and pass the cars ahead. Steer with the arrow keys and brake with the down arrow.";
        startButton.textContent = "Start race";
        status.textContent = "Race in progress. Watch how downforce rises with speed.";
        render();
        updateDashboard();
        animationFrame = requestAnimationFrame(frame);
    }

    document.addEventListener("keydown", (event) => {
        const formControl = event.target.closest("button, input, select, textarea");
        if (
            !formControl &&
            ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " "].includes(event.key)
        ) {
            event.preventDefault();
        }
        keys.add(event.key);
        if (event.key === " " && !formControl && !running && (!finished || crashed)) startRace();
    });
    document.addEventListener("keyup", (event) => keys.delete(event.key));
    window.addEventListener("blur", () => {
        keys.clear();
        heldControls.clear();
    });

    document.querySelectorAll("[data-control]").forEach((button) => {
        const control = button.dataset.control;
        button.addEventListener("pointerdown", (event) => {
            event.preventDefault();
            heldControls.add(control);
            if (!running && !finished) startRace();
        });
        for (const eventName of ["pointerup", "pointerleave", "pointercancel"]) {
            button.addEventListener(eventName, () => heldControls.delete(control));
        }
    });

    startButton.addEventListener("click", startRace);
    quizForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const answer = new FormData(quizForm).get("answer");
        if (!answer) return;
        const correctAnswer = JSON.parse(
            document.getElementById("race-correct-answer").textContent,
        );
        if (answer === correctAnswer) {
            feedback.textContent = "Correct! Downforce pushes the car onto the track and helps it grip the road.";
        } else {
            const correctLabel = quizForm.querySelector(`input[value="${correctAnswer}"]`)
                ?.closest(".race-answer")
                ?.querySelector("span:last-child")
                ?.textContent;
            feedback.textContent = `Not quite. The best answer is: ${correctLabel}`;
        }
        if (returnToClassLink) returnToClassLink.hidden = false;
        restartButton.hidden = false;
    });
    restartButton.addEventListener("click", startRace);

    render();
    updateDashboard();
})();
