#!/usr/bin/env bash
# Use the same package boundary for beta detection, promotion and publication.
package_paths=(custom_components hacs.json ':(exclude)**/*.md' ':(exclude)**/*.rst')
