function setupStudyToolbar() {
  const article = document.querySelector("article")
  if (!article) return

  document.querySelectorAll(".chem-study-toolbar").forEach((el) => el.remove())

  const callouts = Array.from(article.querySelectorAll<HTMLElement>(".callout.is-collapsible"))
  const clozes = Array.from(article.querySelectorAll<HTMLElement>("u"))

  if (callouts.length === 0 && clozes.length === 0) return

  const toolbar = document.createElement("div")
  toolbar.className = "chem-study-toolbar"

  if (callouts.length > 0) {
    const btnAns = document.createElement("button")
    btnAns.type = "button"
    btnAns.className = "chem-study-btn"

    const syncLabel = () => {
      const allOpen = callouts.every((c) => !c.classList.contains("is-collapsed"))
      btnAns.textContent = allOpen ? "隐藏全部答案" : "显示全部答案"
      btnAns.setAttribute("aria-pressed", allOpen ? "true" : "false")
    }
    syncLabel()

    btnAns.addEventListener("click", () => {
      const allOpen = callouts.every((c) => !c.classList.contains("is-collapsed"))
      for (const c of callouts) {
        const isCollapsed = c.classList.contains("is-collapsed")
        if (allOpen && !isCollapsed) {
          c.querySelector<HTMLElement>(".callout-title")?.click()
        } else if (!allOpen && isCollapsed) {
          c.querySelector<HTMLElement>(".callout-title")?.click()
        }
      }
      setTimeout(syncLabel, 0)
    })

    for (const c of callouts) {
      c.querySelector(".callout-title")?.addEventListener("click", () => {
        setTimeout(syncLabel, 0)
      })
    }

    toolbar.appendChild(btnAns)
  }

  if (clozes.length > 0) {
    const btnCloze = document.createElement("button")
    btnCloze.type = "button"
    btnCloze.className = "chem-study-btn"

    const syncClozeLabel = () => {
      const masked = article.getAttribute("data-cloze") === "masked"
      btnCloze.textContent = masked ? "显示填空答案" : "开启背诵遮罩"
      btnCloze.setAttribute("aria-pressed", masked ? "true" : "false")
    }
    syncClozeLabel()

    btnCloze.addEventListener("click", () => {
      const masked = article.getAttribute("data-cloze") === "masked"
      if (masked) {
        article.removeAttribute("data-cloze")
        clozes.forEach((u) => u.classList.remove("revealed"))
      } else {
        article.setAttribute("data-cloze", "masked")
        clozes.forEach((u) => u.classList.remove("revealed"))
      }
      syncClozeLabel()
    })

    for (const u of clozes) {
      u.addEventListener("click", () => {
        if (article.getAttribute("data-cloze") === "masked") {
          u.classList.toggle("revealed")
        }
      })
    }

    toolbar.appendChild(btnCloze)
  }

  article.prepend(toolbar)
}

document.addEventListener("nav", setupStudyToolbar)
if (document.readyState !== "loading") {
  setupStudyToolbar()
} else {
  document.addEventListener("DOMContentLoaded", setupStudyToolbar)
}
