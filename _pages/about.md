---
layout: default
title: 崔文帅
permalink: /
section: home
redirect_from: [/about/, /about.html]
---
<div class="intro">
  <div class="bio">
    <h1>崔文帅 <span>Wenshuai Cui</span></h1>
    <p>我在西北工业大学读研，专业是网络与信息安全。现在是腾讯的后端开发实习生，主要用 Go 做浏览器自动化和多智能体协作。</p>
    <div class="actions">
      <a class="button primary" href="mailto:{{ site.author.email }}">{% include icon.html name="mail" %}联系我</a>
      <a class="button" href="https://github.com/{{ site.author.github }}">GitHub {% include icon.html name="external" %}</a>
    </div>
  </div>
  <div class="desk" aria-hidden="true">{% include desk.svg %}</div>
</div>

<section>
  <div class="section-head"><h2>项目</h2><a href="/portfolio/">全部项目 {% include icon.html name="arrow" %}</a></div>
  {% include projects.html %}
</section>

<section>
  <div class="section-head"><h2>最近的笔记</h2><a href="/year-archive/">全部笔记 {% include icon.html name="arrow" %}</a></div>
  {% for post in site.posts limit:3 %}{% include note.html %}{% endfor %}
</section>
