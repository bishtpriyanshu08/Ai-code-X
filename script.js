// ----------------------------------------------------
// AiCodeX Frontend Script
// Handles example chips, translator requests, and copy actions
// ----------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
  // DOM Elements
  const nlpInput = document.getElementById("nlp-input");
  const langSelect = document.getElementById("lang-select");
  const btnGenerate = document.getElementById("btn-generate");
  const btnClear = document.getElementById("btn-clear");
  const btnCopy = document.getElementById("btn-copy");
  const codeOutput = document.getElementById("code-output");
  const runOutput = document.getElementById("run-output");
  const statusText = document.getElementById("status-text");

  // Examples Mapping
  const examples = {
    "chip-en-add": `create a variable x with value 10
create a variable y with value 20
add x and y and store the result in z
show z on screen`,

    "chip-en-ifelse": `let score be 7
if score is greater than 5
say "You passed!"
otherwise
say "Try again"
end`,

    "chip-en-loop": `for each number i from 1 to 5
show i
end`,

    "chip-en-hello": `say "Hello, World!"`,

    "chip-hi-add": `ek number banao jiska naam x ho aur value 10 ho
ek number banao jiska naam y ho aur value 5 ho
x aur y ko jodo aur z mein rakh do
z dikhao`,

    "chip-hi-ifelse": `x ki value 8 hai
agar x 5 se bada ho
"x bada hai" likho
warna
"x chota hai" likho
khatam`,

    "chip-hi-loop": `i ko 1 se 10 tak chalao
i dikhao
khatam`,

    "chip-hi-sub": `x ki value 15 hai
y ki value 4 hai
x se y hatao aur result z mein rakh do
z ki value dikhao`
  };

  // Status helper
  function setStatus(msg, isSuccess = true) {
    statusText.textContent = msg;
    statusText.style.color = isSuccess ? "var(--text-muted)" : "var(--accent-red)";
  }

  // Example Chips Event Listeners
  Object.keys(examples).forEach(id => {
    const chip = document.getElementById(id);
    if (chip) {
      chip.addEventListener("click", () => {
        nlpInput.value = examples[id];
        setStatus(`Example loaded: ${chip.textContent}`);
      });
    }
  });

  // Clear Event Listener
  btnClear.addEventListener("click", () => {
    nlpInput.value = "";
    codeOutput.textContent = "// Code will generate here...";
    runOutput.textContent = "Output will stream here after compilation...";
    setStatus("Ready — select an example chip or write instructions to start.");
  });

  // Copy Code Event Listener
  btnCopy.addEventListener("click", () => {
    const code = codeOutput.textContent.trim();
    if (code && code !== "// Code will generate here...") {
      navigator.clipboard.writeText(code)
        .then(() => {
          const oldText = btnCopy.innerHTML;
          btnCopy.innerHTML = "✅ Copied!";
          setStatus("📋 Code copied to clipboard!");
          setTimeout(() => {
            btnCopy.innerHTML = oldText;
          }, 2000);
        })
        .catch(err => {
          setStatus("Failed to copy code.", false);
          console.error(err);
        });
    } else {
      setStatus("No code available to copy.", false);
    }
  });

  // Translate and Run Event Listener
  btnGenerate.addEventListener("click", async () => {
    const rawText = nlpInput.value.trim();
    if (!rawText) {
      setStatus("Please enter some instructions first.", false);
      return;
    }

    const lines = rawText.split("\n").map(l => l.trim()).filter(Boolean);
    const language = langSelect.value;

    setStatus(`⚙ Generating ${language} code...`);
    codeOutput.textContent = "// Translating...";
    runOutput.textContent = "Waiting for compilation...";

    try {
      // 1. Call API Translate
      const transResponse = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lines, language })
      });

      if (!transResponse.ok) {
        const errorData = await transResponse.json();
        throw new Error(errorData.detail || "Translation request failed.");
      }

      const transData = await transResponse.json();
      const generatedCode = transData.code;
      codeOutput.textContent = generatedCode;

      // 2. Call API Run
      setStatus(`⚙ Running generated ${language} program...`);
      runOutput.textContent = "Compiling and executing...";

      const runResponse = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: generatedCode, language })
      });

      if (!runResponse.ok) {
        const errorData = await runResponse.json();
        throw new Error(errorData.detail || "Execution request failed.");
      }

      const runData = await runResponse.json();
      runOutput.textContent = runData.output;
      setStatus(`✅ Done — ${language} code successfully generated & executed.`);

    } catch (error) {
      console.error(error);
      setStatus(error.message, false);
      codeOutput.textContent = `// Error:\n${error.message}`;
      runOutput.textContent = "Execution halted due to compilation errors.";
    }
  });
});
