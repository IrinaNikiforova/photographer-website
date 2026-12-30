// Progressive enhancement for "Load more" (REQ-004 BR-10, AC-20). Without JavaScript the link opens the next page.
// The link names the list it extends in data-load-more; the items of the next page are appended to that list.
// Same-origin only: the link target is the page of this site.
(function () {
  "use strict";

  // True while a page is being fetched. A click during that time is ignored (no second request, no duplicate items).
  var pending = false;

  document.addEventListener("click", function (event) {
    var link = event.target instanceof Element ? event.target.closest("a[data-load-more]") : null;
    if (link === null) {
      return;
    }
    var list = document.getElementById(link.getAttribute("data-load-more"));
    if (list === null) {
      return;
    }
    event.preventDefault();
    if (pending) {
      return;
    }
    pending = true;
    link.setAttribute("aria-busy", "true");
    fetch(link.href, { credentials: "same-origin", headers: { Accept: "text/html" } })
      .then(function (response) {
        if (!response.ok || response.redirected) {
          window.location.assign(response.url || link.href);
          return null;
        }
        return response.text();
      })
      .then(function (html) {
        if (html === null) {
          return;
        }
        var doc = new DOMParser().parseFromString(html, "text/html");
        var nextList = doc.getElementById(list.id);
        if (nextList !== null) {
          Array.prototype.forEach.call(nextList.children, function (item) {
            list.appendChild(document.importNode(item, true));
          });
        }
        var nextLink = doc.querySelector("a[data-load-more='" + list.id + "']");
        if (nextLink !== null) {
          link.setAttribute("href", nextLink.getAttribute("href"));
        } else {
          link.parentNode.removeChild(link);
        }
      })
      .catch(function () {
        window.location.assign(link.href);
      })
      .then(function () {
        pending = false;
        link.removeAttribute("aria-busy");
      });
  });
})();
