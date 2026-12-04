<#macro registrationLayout bodyClass="" displayInfo=false displayMessage=true displayRequiredFields=false>
<#assign nmAssetVersion = properties.nmAssetVersion!"1">
<!DOCTYPE html>
<html class="${properties.kcHtmlClass!}"<#if realm.internationalizationEnabled> lang="${locale.currentLanguageTag}"</#if>>

<head>
    <meta charset="utf-8">
    <meta http-equiv="Content-Type" content="text/html; charset=UTF-8" />
    <meta name="robots" content="noindex, nofollow">

    <#if properties.meta?has_content>
        <#list properties.meta?split(' ') as meta>
            <meta name="${meta?split('==')[0]}" content="${meta?split('==')[1]}"/>
        </#list>
    </#if>
    <title>${msg("loginTitle",(realm.displayName!''))}</title>
    <link rel="icon" href="${url.resourcesPath}/img/favicon.ico" />
    <#if properties.stylesCommon?has_content>
        <#list properties.stylesCommon?split(' ') as style>
            <link href="${url.resourcesCommonPath}/${style}" rel="stylesheet" />
        </#list>
    </#if>
    <#if properties.styles?has_content>
        <#list properties.styles?split(' ') as style>
            <link href="${url.resourcesPath}/${style}?v=${nmAssetVersion}" rel="stylesheet" />
        </#list>
    </#if>
    <#if properties.scripts?has_content>
        <#list properties.scripts?split(' ') as script>
            <script src="${url.resourcesPath}/${script}?v=${nmAssetVersion}" type="text/javascript"></script>
        </#list>
    </#if>
    <#if scripts??>
        <#list scripts as script>
            <script src="${script}" type="text/javascript"></script>
        </#list>
    </#if>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" crossorigin="anonymous" referrerpolicy="no-referrer">
    <meta name="darkreader-lock">
</head>

<body class="${properties.kcBodyClass!}">
<div class="${properties.kcLoginClass!}">
    <div id="kc-header" class="${properties.kcHeaderClass!}">
        <div id="kc-header-wrapper" class="${properties.kcHeaderWrapperClass!}">
             <!-- ${kcSanitize(msg("loginTitleHtml",(realm.displayNameHtml!'')))?no_esc} -->
        </div>
    </div>
    <#-- Above the card and in the flow, not pinned to the viewport corner: fixed
         positioning put it on top of the card as soon as the card reached the
         screen edge, which on a narrow phone is always.
         <details> rather than a hover-only menu: the old <a href="#"> trigger
         opened on :hover alone, so the language list could be reached by tab but
         never opened without a pointer. <details> is keyboard-operable and
         carries its own expanded state for assistive tech. -->
    <#if realm.internationalizationEnabled && locale.supported?size gt 1>
        <div class="${properties.kcLocaleMainClass!}" id="kc-locale">
            <#assign nmPinUrl = "">
            <#list locale.supported as l><#if l.label == locale.current><#assign nmPinUrl = l.url></#if></#list>
            <details id="kc-locale-dropdown" class="${properties.kcLocaleDropDownClass!}"<#if nmPinUrl?has_content> data-nm-locale-pin="${nmPinUrl}"</#if>>
                <summary id="kc-current-locale-link" aria-label="${msg('nmLanguageMenu')}: ${locale.current}">${locale.current}</summary>
                <ul class="${properties.kcLocaleListClass!}">
                    <#list locale.supported as l>
                        <li class="${properties.kcLocaleListItemClass!}">
                            <a class="${properties.kcLocaleItemClass!}" href="${l.url}"<#if l.label == locale.current> aria-current="true"</#if>>${l.label}</a>
                        </li>
                    </#list>
                </ul>
            </details>
        </div>
    </#if>
    <div class="${properties.kcFormCardClass!}">
        <#include "logo.ftl">
        <header class="${properties.kcFormHeaderClass!}">
            <#-- The heading element belongs to the page: most emit an <h1 class="nm-head__title">,
                 the sign-in/sign-up pages make their active tab the heading. Wrapping everything
                 in an <h1> here put the subtitle, and the tab strip, inside the heading's name. -->
            <div id="kc-page-title"><#nested "header"></div>
        </header>
      <div id="kc-content">
          <div style="display:flex; flex-direction:column; gap:1rem;">
            <div id="kc-content-wrapper">

              <#-- App-initiated actions should not see warning messages about the need to complete the action -->
              <#-- during login.                                                                               -->
              <#if displayMessage && message?has_content && (message.type != 'warning' || !isAppInitiatedAction??)>
                  <div class="alert-${message.type} ${properties.kcAlertClass!} pf-m-<#if message.type = 'error'>danger<#else>${message.type}</#if>">
                      <div class="pf-c-alert__icon">
                          <#if message.type = 'success'><span class="${properties.kcFeedbackSuccessIcon!}"></span></#if>
                          <#if message.type = 'warning'><span class="${properties.kcFeedbackWarningIcon!}"></span></#if>
                          <#if message.type = 'error'><span class="${properties.kcFeedbackErrorIcon!}"></span></#if>
                          <#if message.type = 'info'><span class="${properties.kcFeedbackInfoIcon!}"></span></#if>
                      </div>
                          <span class="${properties.kcAlertTitleClass!}">${kcSanitize(message.summary)?no_esc}</span>
                  </div>
              </#if>

              <#nested "form">

              <#if auth?has_content && auth.showTryAnotherWayLink()>
                  <form id="kc-select-try-another-way-form" action="${url.loginAction}" method="post">
                      <div class="${properties.kcFormGroupClass!}">
                          <input type="hidden" name="tryAnotherWay" value="on"/>
                          <a href="#" id="try-another-way"
                             onclick="document.forms['kc-select-try-another-way-form'].submit();return false;">${msg("doTryAnotherWay")}</a>
                      </div>
                  </form>
              </#if>

              <#nested "socialProviders">

              <#if displayInfo>
                  <div id="kc-info" class="${properties.kcSignUpClass!}">
                      <div id="kc-info-wrapper" class="${properties.kcInfoAreaWrapperClass!}">
                          <#nested "info">
                      </div>
                  </div>
              </#if>
            </div>
        </div>
      </div>
    </div>
  </div>
</body>
</html>
</#macro>
