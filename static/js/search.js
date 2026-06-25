/* =====================================================================
   SEARCH.JS — navbar live search, fetches /books/search-api/?q=
   and renders a dropdown of matching books beneath the search box.
===================================================================== */
(function () {
  "use strict";

  var input = document.getElementById("navSearchInput");
  var resultsBox = document.getElementById("navSearchResults");
  if (!input || !resultsBox) return;

  var debounceTimer = null;

  function renderResults(books) {
    if (!books.length) {
      resultsBox.innerHTML = '<div class="sl-search-result-item"><span class="author">No books found.</span></div>';
      resultsBox.classList.add("show");
      return;
    }
    resultsBox.innerHTML = books
      .map(function (b) {
        var cover = b.cover
          ? '<img src="' + b.cover + '" alt="">'
          : '<div style="width:34px;height:46px;border-radius:4px;background:var(--paper-soft);"></div>';
        return (
          '<a class="sl-search-result-item" href="' + b.url + '" style="text-decoration:none;color:inherit;">' +
          cover +
          '<span><span class="title">' + b.title + "</span><br>" +
          '<span class="author">' + b.author + "</span></span>" +
          "</a>"
        );
      })
      .join("");
    resultsBox.classList.add("show");
  }

  function runSearch(query) {
    fetch("/books/search-api/?q=" + encodeURIComponent(query))
      .then(function (resp) {
        return resp.json();
      })
      .then(function (data) {
        renderResults(data.results || []);
      })
      .catch(function () {
        resultsBox.classList.remove("show");
      });
  }

  input.addEventListener("input", function () {
    var query = input.value.trim();
    clearTimeout(debounceTimer);
    if (query.length < 2) {
      resultsBox.classList.remove("show");
      return;
    }
    debounceTimer = setTimeout(function () {
      runSearch(query);
    }, 250);
  });

  document.addEventListener("click", function (e) {
    if (!resultsBox.contains(e.target) && e.target !== input) {
      resultsBox.classList.remove("show");
    }
  });

  input.addEventListener("focus", function () {
    if (input.value.trim().length >= 2) {
      resultsBox.classList.add("show");
    }
  });
})();
