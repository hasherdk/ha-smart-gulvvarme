# Smart Gulvvarme

Smart Gulvvarme controls underfloor heating for individual rooms in a building.

## Language

**Building**:
A collection of **rooms** in Smart Gulvvarme. A building can have several gateways.

**Room**:
A part of a **building** with its own **target temperature** and **heating control**.

**Room temperature**:
The most recent air temperature measured in a **room**.

**Target temperature**:
The air temperature that Smart Gulvvarme aims to maintain in a **room**.

**Heating control**:
The process by which Smart Gulvvarme adjusts the heat supplied to a **room**. It accounts for the **target temperature**, the weather forecast and how the room responds to sunlight and wind.

**Comfort level**:
A setting that determines how warm the floor stays once the **room temperature** reaches the **target temperature**. The levels are None, Low, Medium and High. At None, the floor receives heat only when the room needs it.

**Night setback**:
A scheduled reduction in the **target temperature** overnight, followed by a return to a higher daytime temperature.

**Valve duty cycle**:
The percentage of a control period during which the valve for a **room** is open. The length of the period depends in part on the floor type.
_Avoid_: Power in watts, valve opening position

**Manual duty cycle**:
The percentage selected for a **manual override**. It can be prepared during **automatic operation** and takes effect only while the override is active. An unknown selection is distinct from a selection of 0%. The current **valve duty cycle** during **automatic operation** does not tell us which percentage was selected.

**Manual override**:
A mode in which a person or automation sets a fixed **valve duty cycle** for a **room**. A manual setting of 0% turns heating off.

**Automatic operation**:
A mode in which Smart Gulvvarme's **heating control** determines the **valve duty cycle**. The duty cycle can reach 0% while the heating system remains enabled.
