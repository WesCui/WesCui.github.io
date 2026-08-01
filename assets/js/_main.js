/* ==========================================================================
   jQuery plugin settings and other scripts
   ========================================================================== */

$(document).ready(function(){
  // Sticky footer
  var bumpIt = function() {
      $("body").css("margin-bottom", $(".page__footer").outerHeight(true));
    },
    didResize = false;

  bumpIt();

  $(window).resize(function() {
    didResize = true;
  });
  setInterval(function() {
    if (didResize) {
      didResize = false;
      bumpIt();
    }
  }, 250);
  // FitVids init
  $("#main").fitVids();

  // init sticky sidebar
  $(".sticky").Stickyfill();

  var stickySideBar = function(){
    const MINIMUM_WIDTH = 1024;

    // Adjust if the follow button is shown based upon screen size
    var width = $(window).width();
    var show = $(".author__urls-wrapper button").length === 0 ? width > MINIMUM_WIDTH : !$(".author__urls-wrapper button").is(":visible");

    // Don't show the follow button if there is no content for it
    var count = $('.author__urls.social-icons li').length - $('li[class="author__desktop"]').length;
    if (width <= MINIMUM_WIDTH && count === 0) {
      $(".author__urls-wrapper button").hide();
      show = false;
    }

    if (show) {
      // fix
      Stickyfill.rebuild();
      Stickyfill.init();
      $(".author__urls").show();
    } else {
      // unfix
      Stickyfill.stop();
      $(".author__urls").hide();
    }
  };

  stickySideBar();

  $(window).resize(function(){
    stickySideBar();
  });

  // Follow menu drop down
  $(".author__urls-wrapper button").on("click", function() {
    $(".author__urls").fadeToggle("fast", function() {});
    $(".author__urls-wrapper button").toggleClass("open");
  });

  // init smooth scroll, this needs to be slightly more than then fixed masthead height
  $("a").smoothScroll({offset: -65});

  // add lightbox class to all image links
  $("a[href$='.jpg'],a[href$='.jpeg'],a[href$='.JPG'],a[href$='.png'],a[href$='.gif']").addClass("image-popup");

  // Magnific-Popup options
  $(".image-popup").magnificPopup({
    type: 'image',
    tLoading: 'Loading image #%curr%...',
    gallery: {
      enabled: true,
      navigateByImgClick: true,
      preload: [0,1] // Will preload 0 - before current, and 1 after the current image
    },
    image: {
      tError: '<a href="%url%">Image #%curr%</a> could not be loaded.',
    },
    removalDelay: 500, // Delay in milliseconds before popup is removed
    // Class that is added to body when popup is open.
    // make it unique to apply your CSS animations just to this exact popup
    mainClass: 'mfp-zoom-in',
    callbacks: {
      beforeOpen: function() {
        // just a hack that adds mfp-anim class to markup
        this.st.image.markup = this.st.image.markup.replace('mfp-figure', 'mfp-figure mfp-with-anim');
      }
    },
    closeOnContentClick: true,
    midClick: true // allow opening popup on middle mouse click. Always set it to true if you don't provide alternative source.
  });


  // Active navigation state
  var currentPath = window.location.pathname.replace("/index.html", "/");
  $(".greedy-nav a").each(function() {
    var linkPath = this.pathname.replace("/index.html", "/");
    if (linkPath === currentPath) {
      $(this).attr("aria-current", "page");
    }
  });

  // Keep expandable controls understandable to assistive technology
  $(".greedy-nav > button").on("click", function() {
    var button = this;
    window.setTimeout(function() {
      var menuIsOpen = !$(".hidden-links").hasClass("hidden");
      $(button)
        .attr("aria-expanded", menuIsOpen)
        .attr("aria-label", menuIsOpen ? "Close navigation" : "Open navigation");
    }, 0);
  });

  $(".author__urls-wrapper > button").on("click", function() {
    $(this).attr("aria-expanded", $(this).hasClass("open"));
  });

  // Reveal content as it enters the viewport, with a no-motion fallback
  var revealItems = document.querySelectorAll("[data-reveal]");
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduceMotion || !("IntersectionObserver" in window)) {
    revealItems.forEach(function(item) { item.classList.add("is-visible"); });
  } else {
    var revealObserver = new IntersectionObserver(function(entries, observer) {
      entries.forEach(function(entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -36px 0px" });

    revealItems.forEach(function(item) { revealObserver.observe(item); });
  }

  // Let the hero glow respond subtly to pointer movement
  var hero = document.querySelector("[data-tilt]");
  if (hero && !reduceMotion) {
    hero.addEventListener("pointermove", function(event) {
      var bounds = hero.getBoundingClientRect();
      hero.style.setProperty("--pointer-x", ((event.clientX - bounds.left) / bounds.width * 100) + "%");
      hero.style.setProperty("--pointer-y", ((event.clientY - bounds.top) / bounds.height * 100) + "%");
    });
  }

  // Compact back-to-top control for long publication and article pages
  var backToTop = document.querySelector(".back-to-top");
  if (backToTop) {
    var updateBackToTop = function() {
      backToTop.classList.toggle("is-visible", window.scrollY > 520);
    };
    window.addEventListener("scroll", updateBackToTop, { passive: true });
    updateBackToTop();
    backToTop.addEventListener("click", function() {
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    });
  }
});
