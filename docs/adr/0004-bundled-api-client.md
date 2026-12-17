# Bundle an independent API client with the integration

We keep the asynchronous Smart Gulvvarme client in `custom_components/smart_gulvvarme/client/` so [Marketplace](https://contributors.home-assistant.io/marketplace/reference/repository-structure/#integrations) installs it with the integration. This lets us ship a single release while keeping the client reusable.

The client owns HTTP requests, response parsing, domain models and API errors. It accepts an HTTP session from its caller. The integration owns Home Assistant configuration, polling, entities and translations. An automated check will enforce that the client does not import Home Assistant or the surrounding integration.

We can publish the client separately on PyPI from this repository if another consumer needs it or we pursue [Home Assistant Core inclusion](https://contributors.home-assistant.io/core/integrations/api-library/).
