# Flutter Engineering Specification

**Version:** 1.1.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Mobile Engineering
**Last Updated:** 2026-03-26

---

## 1. Purpose

This specification defines Flutter and Dart engineering standards for Dutch Bros mobile applications. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with mobile-specific patterns, state management guidelines, and platform requirements.

**Applies to:** All Flutter projects including iOS and Android applications.

**Architecture Reference:** [Layered Architecture](https://verygood.ventures/blog/very-good-flutter-architecture/)

---

## 2. Tooling Requirements

| ID          | Requirement                                                                             | Level  | Tool                                                                                         |
| ----------- | --------------------------------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------- |
| FL-TOOL-001 | Projects MUST use Flutter 3.38+                                                         | MUST   | [flutter](https://flutter.dev/)                                                              |
| FL-TOOL-002 | Projects MUST use Dart 3.8+                                                             | MUST   | [dart](https://dart.dev/)                                                                    |
| FL-TOOL-003 | Projects MUST use very_good_analysis for linting                                        | MUST   | [very_good_analysis](https://pub.dev/packages/very_good_analysis)                            |
| FL-TOOL-004 | Projects MUST use test for pure Dart code and flutter_test for widget/integration tests | MUST   | [test](https://pub.dev/packages/test), [flutter_test](https://pub.dev/packages/flutter_test) |
| FL-TOOL-005 | Projects MUST use equatable for value equality                                          | MUST   | [equatable](https://pub.dev/packages/equatable)                                              |
| FL-TOOL-006 | Projects MUST use json_serializable for JSON models                                     | MUST   | [json_serializable](https://pub.dev/packages/json_serializable)                              |
| FL-TOOL-007 | Projects MUST use go_router for navigation                                              | MUST   | [go_router](https://pub.dev/packages/go_router)                                              |
| FL-TOOL-008 | Projects MUST use flutter_bloc for presentation-layer state management                  | MUST   | [flutter_bloc](https://pub.dev/packages/flutter_bloc)                                        |
| FL-TOOL-009 | Projects MUST use hydrated_bloc for persisted state management                          | MUST   | [hydrated_bloc](https://pub.dev/packages/hydrated_bloc)                                      |
| FL-TOOL-010 | Projects MUST use bloc_test for BLoC unit testing                                       | MUST   | [bloc_test](https://pub.dev/packages/bloc_test)                                              |
| FL-TOOL-011 | Projects MUST use mocktail for test mocks                                               | MUST   | [mocktail](https://pub.dev/packages/mocktail)                                                |
| FL-TOOL-012 | Projects MUST use http for HTTP requests                                                | MUST   | [http](https://pub.dev/packages/http)                                                        |
| FL-TOOL-013 | Projects SHOULD use very_good_cli for package scaffolds                                 | SHOULD | [very_good_cli](https://pub.dev/packages/very_good_cli)                                      |
| FL-TOOL-014 | Projects SHOULD use mason for code generation bricks                                    | SHOULD | [mason](https://pub.dev/packages/mason)                                                      |

### 2.1 Flutter Version

```yaml
# pubspec.yaml
environment:
  sdk: ">=3.8.0 <4.0.0"
  flutter: 3.38.6
```

### 2.2 Analysis Options

Projects MUST use `very_good_analysis` as the base lint ruleset. Project-specific overrides are permitted but SHOULD be minimal.

```yaml
# analysis_options.yaml
include: package:very_good_analysis/analysis_options.5.0.0.yaml

analyzer:
  exclude:
    - lib/generated/*
    - lib/**.g.dart
    - bricks/**/__brick__/**

linter:
  rules:
    public_member_api_docs: true

formatter:
  trailing_commas: automate
```

---

## 3. Project Architecture

| ID          | Requirement                                                                                                         | Level  | Rationale                                                             |
| ----------- | ------------------------------------------------------------------------------------------------------------------- | ------ | --------------------------------------------------------------------- |
| FL-ARCH-001 | Projects MUST follow layered architecture                                                                           | MUST   | Testability                                                           |
| FL-ARCH-002 | Features MUST be organized as top-level directories                                                                 | MUST   | Modularity                                                            |
| FL-ARCH-003 | Business logic MUST be separated from UI via BLoC                                                                   | MUST   | Maintainability                                                       |
| FL-ARCH-004 | Data and domain layers MUST live in local packages                                                                  | MUST   | Reusability / isolation                                               |
| FL-ARCH-005 | Dependencies MUST flow from presentation toward data                                                                | MUST   | Layered architecture                                                  |
| FL-ARCH-006 | Each BLoC MUST be testable in isolation                                                                             | MUST   | Layered architecture                                                  |
| FL-ARCH-007 | Data layer MUST use repositories to abstract API / DB calls                                                         | MUST   | Layered architecture                                                  |
| FL-ARCH-008 | Presentation layer MUST only depend on domain and BLoC outputs                                                      | MUST   | Layered architecture                                                  |
| FL-ARCH-009 | Features SHOULD expose public interfaces only via domain layer                                                      | SHOULD | Layered architecture                                                  |
| FL-ARCH-010 | Reusable widgets MUST use callbacks (e.g., `onTap`, `onChanged`) instead of directly depending on BLoCs or services | MUST   | Keeps widgets portable and testable without state management coupling |

### 3.1 Project Structure

```text
lib/
├── main/                           # Bootstrap and entry point
│   └── bootstrap/
├── app/                            # App widget, router, global blocs
│   ├── app_router/                 # GoRouter setup, AppRoute
│   ├── bloc/                       # App-level bloc (auth state, etc.)
│   ├── view/                       # App widget with MultiRepositoryProvider
│   └── widgets/                    # App-level shared widgets (prefer app_ui)
├── [feature_name]/                 # Each feature is a top-level directory
│   ├── bloc/                       # BLoC: events, state, bloc
│   ├── view/                       # Pages and views
│   ├── widgets/                    # Feature-specific widgets (prefer app_ui)
│   └── models/                     # Feature-specific models (optional)
├── helpers/                        # Shared helpers and utilities
├── l10n/                           # Localization (ARB files)
└── generated/                      # Generated code (flutter_gen)

packages/
├── [name]_repository/              # Domain layer — repositories
├── [name]_data_source/             # Data layer — data sources
├── [name]_api/                     # Data layer — API clients
├── app_ui/                         # Shared UI: theme, typography, widgets
└── utilities/                      # Shared utilities
```

> **Widget placement:** Widgets SHOULD be created in `packages/app_ui/` rather than inside a feature's `widgets/` directory. A feature-local `widgets/` directory is reserved for widgets that are tightly coupled to a single feature's BLoC state and are unlikely to be reused elsewhere. Any widget that is — or may become — reusable across features MUST live in `app_ui`.

### 3.2 Layer Responsibilities

The architecture follows [layered architecture](https://verygood.ventures/blog/very-good-flutter-architecture/) with four layers:

| Layer              | Location                                                            | Responsibility                                                   | Dependencies          |
| ------------------ | ------------------------------------------------------------------- | ---------------------------------------------------------------- | --------------------- |
| **Data**           | `packages/*_api/`, `packages/*_data_source/`                        | API clients, raw data access                                     | External SDKs         |
| **Domain**         | `packages/*_repository/`                                            | Transform data, domain models                                    | Data layer            |
| **Business Logic** | `lib/[feature]/bloc/`                                               | Manage state via BLoC                                            | Domain (repositories) |
| **Presentation**   | `lib/[feature]/view/`, `lib/[feature]/widgets/`, `packages/app_ui/` | Render UI based on state; reusable widgets MUST live in `app_ui` | Business Logic        |

```mermaid
graph TD
    Presentation["Presentation (view, widgets)"] --> BusinessLogic["Business Logic (BLoC)"]
    BusinessLogic --> Domain["Domain (repositories)"]
    Domain --> Data["Data (APIs, data sources)"]
    Data --> External["External SDKs / APIs"]
```

### 3.3 Dependency Injection

Repositories MUST be created during bootstrap and provided via `MultiRepositoryProvider` at the app root. BLoCs MUST receive repositories through constructor injection using `context.read<Repository>()`.

```dart
// lib/app/view/app.dart
return MultiRepositoryProvider(
  providers: [
    RepositoryProvider.value(value: _userRepository),
    RepositoryProvider.value(value: _orderRepository),
    RepositoryProvider.value(value: _analyticsRepository),
    // ...
  ],
  child: MultiBlocProvider(
    providers: [
      BlocProvider(create: (_) => AppBloc(/* ... */)),
      // ...
    ],
    child: const AppView(),
  ),
);
```

```dart
// Feature-level BLoC creation
BlocProvider(
  create: (context) => HomeBloc(
    userRepository: context.read<UserRepository>(),
    orderRepository: context.read<OrderRepository>(),
    analyticsRepository: context.read<AnalyticsRepository>(),
  ),
  child: const HomeView(),
)
```

### 3.4 Internal Packages

Data and domain layers MUST be isolated in internal packages under `packages/`. This enables independent testing, version migration, and potential reuse across apps.

Generate new packages using `very_good_cli`:

```sh
# Dart package
very_good create packages/package_name -t dart_pkg --desc "Package description"

# Flutter package
very_good create packages/package_name -t flutter_pkg --desc "Package description"
```

---

## 4. Class Modifiers

Classes MUST use the least-permissive modifier by default to prevent architectural drift. Dart 3 class modifiers enforce intent at the language level — apply them proactively rather than retroactively.

| ID         | Requirement                                                                                                       | Level | Rationale                                                     |
| ---------- | ----------------------------------------------------------------------------------------------------------------- | ----- | ------------------------------------------------------------- |
| FL-CLS-001 | Widget classes MUST be declared `final`                                                                           | MUST  | Widgets are not designed for inheritance                      |
| FL-CLS-002 | Data model classes MUST be declared `final`                                                                       | MUST  | Prevents fragile-base-class issues                            |
| FL-CLS-003 | Classes intended only for implementation (not extension) MUST use `interface class` or `abstract interface class` | MUST  | Enables mocking while blocking inheritance                    |
| FL-CLS-004 | Classes designed for stable inheritance MUST use `base`                                                           | MUST  | Guarantees super calls are preserved                          |
| FL-CLS-005 | Bare `class` (no modifier) MUST NOT be used unless both extension and implementation are intentionally allowed    | MUST  | Least privilege by default                                    |
| FL-CLS-006 | `sealed` MUST be used for exhaustive type hierarchies (e.g., events, states)                                      | MUST  | Compiler-enforced exhaustiveness                              |
| FL-CLS-007 | Constructor defaults MUST only be used for values mandated by business logic, not for convenience                 | MUST  | Prevents hidden assumptions                                   |
| FL-CLS-008 | Constructors MUST use nullable parameters with internal fallbacks instead of hardcoded defaults                   | MUST  | Allows callers to pass conditional values without boilerplate |

### 4.1 Modifier Quick Reference

| Modifier                   | Extend | Implement | Use When                                     |
| -------------------------- | ------ | --------- | -------------------------------------------- |
| `final`                    | No     | No        | Widgets, data models, utilities              |
| `interface class`          | No     | Yes       | Contracts intended for mocking/DI            |
| `abstract interface class` | No     | Yes       | Abstract contracts (repositories, services)  |
| `base`                     | Yes    | No        | Stable inheritance hierarchies               |
| `sealed`                   | Yes    | No        | Exhaustive pattern matching (events) |
| `class` (bare)             | Yes    | Yes       | Only when both are intentionally needed      |

### 4.2 Constructor Defaults

Hardcoded default values in constructors obscure required data and prevent callers from passing conditional values cleanly. Use nullable parameters and resolve defaults internally so the call site retains full control.

```dart
// BAD — hardcoded convenience default hides intent
final class AppConfig {
  const AppConfig({this.theme = 'light'});

  final String theme;
}

// GOOD — nullable parameter with internal fallback
final class AppConfig {
  AppConfig({String? theme}) : theme = theme ?? 'light';

  final String theme;
}
```

A default value is only appropriate when the business domain mandates it (e.g., `this.status = OrderStatus.pending` if every new order starts pending by rule). If a value is merely "usually X," make the parameter required or nullable — do not encode assumptions.

---

## 5. State Management

| ID           | Requirement                                                                                           | Level | Rationale                          |
| ------------ | ----------------------------------------------------------------------------------------------------- | ----- | ---------------------------------- |
| FL-STATE-001 | Projects MUST use flutter_bloc for state management in the presentation layer and bloc for all others | MUST  | Consistency                        |
| FL-STATE-002 | UI state MUST be immutable                                                                            | MUST  | Predictability                     |
| FL-STATE-003 | Side effects MUST be handled in the BLoC layer                                                        | MUST  | Separation                         |
| FL-STATE-004 | Events MUST extend Equatable                                                                          | MUST  | Testability                        |
| FL-STATE-005 | States MUST extend Equatable with manual copyWith                                                     | MUST  | Predictability                     |
| FL-STATE-006 | Domain models included in state MUST be immutable                                                     | MUST  | Predictability and consistency     |
| FL-STATE-007 | BLoC side effects MUST not directly mutate state                                                      | MUST  | Prevents unpredictable UI behavior |
| FL-STATE-008 | Projects MAY use hydrated_bloc for state persistence                                                  | MAY   | Consistency                        |

### 5.1 BLoC Pattern

Events MUST use `sealed class` extending `Equatable`. States MUST use `Equatable` with a status enum and a manual `copyWith` method.

```dart
// lib/rewards/bloc/rewards_event.dart

part of 'rewards_bloc.dart';

sealed class RewardsEvent extends Equatable {
  const RewardsEvent();
}

class RewardsRequested extends RewardsEvent {
  const RewardsRequested({required this.userId});

  final String userId;

  @override
  List<Object?> get props => [userId];
}

class RewardsRefreshRequested extends RewardsEvent {
  const RewardsRefreshRequested();

  @override
  List<Object?> get props => [];
}
```

```dart
// lib/rewards/bloc/rewards_state.dart

part of 'rewards_bloc.dart';

enum RewardsStatus { initial, loading, success, failure }

class RewardsState extends Equatable {
  const RewardsState({
    this.status = RewardsStatus.initial,
    this.points = 0,
    this.rewards = const [],
    this.error,
  });

  final RewardsStatus status;
  final int points;
  final List<Reward> rewards;
  final String? error;

  RewardsState copyWith({
    RewardsStatus? status,
    int? points,
    List<Reward>? rewards,
    ValueGetter<String?>? error,
  }) {
    return RewardsState(
      status: status ?? this.status,
      points: points ?? this.points,
      rewards: rewards ?? this.rewards,
      error: error != null ? error() : this.error,
    );
  }

  @override
  List<Object?> get props => [status, points, rewards, error];
}
```

```dart
// lib/rewards/bloc/rewards_bloc.dart

import 'package:bloc/bloc.dart';
import 'package:equatable/equatable.dart';
import 'package:rewards_repository/rewards_repository.dart';
import 'package:user_repository/user_repository.dart';

part 'rewards_event.dart';
part 'rewards_state.dart';

class RewardsBloc extends Bloc<RewardsEvent, RewardsState> {
  RewardsBloc({
    required RewardsRepository rewardsRepository,
    required UserRepository userRepository,
  })  : _rewardsRepository = rewardsRepository,
        _userRepository = userRepository,
        super(const RewardsState()) {
    on<RewardsRequested>(_onRewardsRequested);
    on<RewardsRefreshRequested>(_onRefreshRequested);
  }

  final RewardsRepository _rewardsRepository;
  final UserRepository _userRepository;

  Future<void> _onRewardsRequested(
    RewardsRequested event,
    Emitter<RewardsState> emit,
  ) async {
    emit(state.copyWith(status: RewardsStatus.loading));
    try {
      final rewards = await _rewardsRepository.getUserAvailableRewards(
        event.userId,
      );
      final user = _userRepository.currentUser;
      emit(
        state.copyWith(
          status: RewardsStatus.success,
          rewards: rewards,
          points: user?.points ?? 0,
        ),
      );
    } catch (error, stackTrace) {
      addError(error, stackTrace);
      emit(
        state.copyWith(
          status: RewardsStatus.failure,
          error: error.toString(),
        ),
      );
    }
  }

  Future<void> _onRefreshRequested(
    RewardsRefreshRequested event,
    Emitter<RewardsState> emit,
  ) async {
    final user = _userRepository.currentUser;
    if (user == null) return;
    add(RewardsRequested(userId: user.id));
  }
}
```

---

## 6. Data Models

| ID | Requirement | Level | Rationale |
| --- | --- | --- | --- |
| FL-MODEL-001 | Models MUST be immutable | MUST | Predictability |
| FL-MODEL-002 | Models MUST extend Equatable | MUST | Value equality |
| FL-MODEL-003 | JSON serialization MUST use json_serializable | MUST | Type safety |
| FL-MODEL-004 | Nested models MUST also be immutable and extend Equatable | MUST | Consistency across layers |
| FL-MODEL-005 | JSON serialization MUST use `@JsonSerializable`; configuration properties (e.g. `createToJson`, `fieldRename`, `ignoreUnannotated`) are optional and SHOULD be set based on the API contract | MUST | Enforces code-generated type-safe serialization; annotation config is context-dependent |
| FL-MODEL-006 | `@JsonKey(name: '...')` MUST be used when the JSON key cannot be inferred from the field name via the active `fieldRename` strategy, or when no `fieldRename` is configured | MUST | Ensures fields are correctly mapped when automatic name derivation is insufficient |
| FL-MODEL-007 | `@JsonKey` without a `name` SHOULD be avoided unless additional properties (e.g. `defaultValue`, `includeIfNull`) are needed — do not annotate purely for the sake of annotating | SHOULD | Prevents unnecessary boilerplate while preserving explicit control where it matters |
| FL-MODEL-008 | Models SHOULD implement copyWith | SHOULD | Immutable updates |

### 6.1 Domain Model

Domain models live in repository packages and extend `Equatable`.

```dart
// packages/order_repository/lib/src/model/shop.dart

import 'package:equatable/equatable.dart';
import 'package:json_annotation/json_annotation.dart';

part 'shop.g.dart';

// Optional config — set based on the API contract.


// e.g. if the API uses snake_case keys and this is a read-only DTO:


// @JsonSerializable(createToJson: false, fieldRename: FieldRename.snake)


@JsonSerializable()
final class Shop extends Equatable {
  const Shop({
    required this.id,
    required this.extRef,
    required this.name,
    required this.streetAddress,
    required this.city,
    required this.state,
    required this.zip,
    required this.latitude,
    required this.longitude,
    required this.isCurrentlyOpen,
  });

  factory Shop.fromJson(Map<String, dynamic> json) => _$ShopFromJson(json);

  // No annotation needed — Dart field name matches the JSON key exactly.
  final int id;
  final String extRef;
  final String name;
  final String city;
  final String state;
  final String zip;
  final double latitude;
  final double longitude;
  final bool isCurrentlyOpen;

  // @JsonKey required — JSON key differs from the Dart field name.
  @JsonKey(name: 'street_address_1')
  final String streetAddress;

  @override
  List<Object?> get props => [
    id, extRef, name, streetAddress, city, state, zip,
    latitude, longitude, isCurrentlyOpen,
  ];
}
```

### 6.2 Feature-Specific Model

Models specific to a feature's presentation logic live inside the feature directory.

```dart
// lib/home/bloc/home_state.dart (presentation model within state)

class ContentCard extends Equatable {
  const ContentCard({
    required this.id,
    required this.title,
    required this.description,
    required this.imageUrl,
    this.viewed = false,
  });

  factory ContentCard.fromRepository(CachedContentCard card) {
    return ContentCard(
      id: card.id,
      title: card.title,
      description: card.description,
      imageUrl: card.imageUrl,
    );
  }

  final String id;
  final String title;
  final String description;
  final String imageUrl;
  final bool viewed;

  ContentCard copyWith({
    String? id,
    String? title,
    String? description,
    String? imageUrl,
    bool? viewed,
  }) {
    return ContentCard(
      id: id ?? this.id,
      title: title ?? this.title,
      description: description ?? this.description,
      imageUrl: imageUrl ?? this.imageUrl,
      viewed: viewed ?? this.viewed,
    );
  }

  @override
  List<Object?> get props => [id, title, description, imageUrl, viewed];
}
```

---

## 7. Error Handling

| ID         | Requirement                                                   | Level  | Rationale         |
| ---------- | ------------------------------------------------------------- | ------ | ----------------- |
| FL-ERR-001 | Errors MUST be handled via try/catch with status enums        | MUST   | Predictability    |
| FL-ERR-002 | API exceptions MUST be typed                                  | MUST   | Type safety       |
| FL-ERR-003 | Network errors MUST be caught, logged, and reflected in state | MUST   | User experience   |
| FL-ERR-004 | Data layer MUST throw typed exceptions for all failure        | MUST   | Consistency       |
| FL-ERR-005 | BLoC MUST map exceptions to user-facing state                 | MUST   | UI predictability |
| FL-ERR-006 | UI MUST NOT handle exceptions directly                        | MUST   | Architecture      |
| FL-ERR-007 | Critical errors SHOULD be reported to Sentry                  | SHOULD | Monitoring        |
| FL-ERR-008 | Errors SHOULD be logged using dutch_bros_logger or equivalent | SHOULD | Observability     |

### 7.1 API Exception Types

API clients MUST define typed exception classes that capture request context.

```dart
// packages/dutch_bros_api/lib/src/dutch_bros_api_exception.dart

class DutchBrosApiException implements Exception {
  const DutchBrosApiException({
    required this.path,
    required this.method,
    required this.details,
    required this.message,
    required this.status,
    this.friendlyMessage,
    this.errorCodes,
  });

  DutchBrosApiException.badResponse(
    Response response, {
    required this.path,
    required this.method,
    this.friendlyMessage,
    this.errorCodes,
  })  : message = '[$method] $path returned ${response.statusCode} status',
        details = response.body,
        status = response.statusCode;

  final String path;
  final String method;
  final String message;
  final String? friendlyMessage;
  final Object? details;
  final int? status;
  final List<String>? errorCodes;

  @override
  String toString() => '$message\n$details';
}
```

### 7.2 BLoC Error Handling Pattern

BLoC event handlers MUST wrap asynchronous operations in try/catch blocks and emit a failure status. Use a status enum in state rather than Result/Either types.

```dart
// Inside a BLoC event handler
Future<void> _onDataRequested(
  DataRequested event,
  Emitter<FeatureState> emit,
) async {
  emit(state.copyWith(status: FeatureStatus.loading));
  try {
    final data = await _repository.fetchData();
    emit(
      state.copyWith(
        status: FeatureStatus.success,
        data: data,
      ),
    );
  } catch (error, stackTrace) {
    _logger.exception(error, stackTrace);
    emit(
      state.copyWith(
        status: FeatureStatus.failure,
        error: error.toString(),
      ),
    );
  }
}
```

For features that need granular error categorization, use a typed failure enum:

```dart
enum OrderFailureType { network, payment, unavailableProduct, unknown }

class OrderState extends Equatable {
  const OrderState({
    this.status = OrderStatus.initial,
    this.failureType,
    // ...
  });

  final OrderStatus status;
  final OrderFailureType? failureType;
  // ...
}
```

---

## 8. Navigation

| ID         | Requirement                                                                                                                                               | Level  | Rationale                                                                             |
| ---------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------- |
| FL-NAV-001 | Projects MUST use go_router for routing                                                                                                                   | MUST   | Testability                                                                           |
| FL-NAV-002 | Tab navigation MUST use StatefulShellRoute                                                                                                                | MUST   | State retention                                                                       |
| FL-NAV-003 | Auth redirects MUST be stream-driven via AppBloc                                                                                                          | MUST   | Consistency                                                                           |
| FL-NAV-004 | Deep linking SHOULD be supported                                                                                                                          | SHOULD | User experience                                                                       |
| FL-NAV-005 | Dialogs, bottom sheets, and toasts MUST use Flutter's built-in Navigator (`showDialog`, `showModalBottomSheet`, `ScaffoldMessenger`) instead of go_router | MUST   | go_router is for page routing; overlays are transient UI, not navigation destinations |

### 8.1 Router Configuration

```dart
// lib/app/app_router/app_router.dart

class AppRouter {
  AppRouter({
    required AppBloc appBloc,
    required GlobalKey<NavigatorState> navigatorKey,
  }) {
    _goRouter = GoRouter(
      initialLocation: HomePage.routeName,
      refreshListenable: GoRouterRefreshStream(appBloc.stream),
      navigatorKey: navigatorKey,
      debugLogDiagnostics: true,
      routes: [
        // Top-level routes (login, onboarding, etc.)
        AppRoute(
          path: LobbyPage.routeName,
          appStatuses: const {AppStatus.lobbyRequired, AppStatus.normalGuest},
          pageBuilder: (context, state) => NoTransitionPage(
            child: LobbyPage.pageBuilder(context, state),
          ),
        ),
        // Bottom tab navigation
        StatefulShellRoute.indexedStack(
          pageBuilder: (context, __, navigationShell) => NoTransitionPage(
            child: Scaffold(
              body: navigationShell,
              bottomNavigationBar: DBBottomNavigationBar(
                selectedItem: navigationShell.currentIndex,
                onItemTap: navigationShell.goBranch,
              ),
            ),
          ),
          branches: [
            StatefulShellBranch(routes: [/* Home routes */]),
            StatefulShellBranch(routes: [/* Rewards routes */]),
            StatefulShellBranch(routes: [/* Shops & Menu routes */]),
            // ...
          ],
        ),
      ],
    );
  }

  late final GoRouter _goRouter;
  GoRouter get routes => _goRouter;
}
```

### 8.2 AppRoute Pattern

Use a custom `AppRoute` subclass to enforce status-based access control on routes:

```dart
// lib/app/app_router/app_route.dart

class AppRoute extends GoRoute {
  AppRoute({
    required super.path,
    super.name,
    super.builder,
    super.pageBuilder,
    super.parentNavigatorKey,
    super.routes = const <RouteBase>[],
    this.appStatuses = const {AppStatus.normal, AppStatus.normalGuest},
    this.additionalRedirect,
  });

  final Set<AppStatus> appStatuses;
  final GoRouterRedirect? additionalRedirect;

  @override
  GoRouterRedirect get redirect => (context, state) async {
    final currentStatus = context.read<AppBloc>().state.status;
    final forward = appStatuses.contains(currentStatus)
        ? null
        : currentStatus.route;
    if (forward != null) return forward;
    return await additionalRedirect?.call(context, state);
  };
}
```

---

## 9. Testing Requirements

| ID          | Requirement                                                                                                                           | Level  | Rationale                                                                |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------ |
| FL-TEST-001 | BLoCs MUST have unit tests covering all event-to-state transitions                                                                    | MUST   | Logic coverage                                                           |
| FL-TEST-002 | BLoC tests MUST verify success, failure, and edge case scenarios                                                                      | MUST   | Reliability                                                              |
| FL-TEST-003 | Repositories and data sources MUST have unit tests with mocked dependencies                                                           | MUST   | Isolation                                                                |
| FL-TEST-004 | Widget tests MUST cover all interactions                                                                                              | MUST   | UI coverage                                                              |
| FL-TEST-005 | Unit and widget tests in `test/` MUST mirror the `lib/` structure                                                                     | MUST   | Traceability to implementation                                           |
| FL-TEST-006 | Integration and acceptance tests MUST be organized by feature or user journey in `integration_test/`, not by `lib/` structure         | MUST   | Tests requirements without coupling to implementation                    |
| FL-TEST-007 | Integration and acceptance tests MUST cover critical flows from the Feature Brief                                                     | MUST   | E2E coverage                                                             |
| FL-TEST-008 | Higher-level tests MUST validate externally observable behavior and MUST NOT depend on internal architecture details                  | MUST   | Black-box verification                                                   |
| FL-TEST-009 | Golden tests SHOULD be used for UI snapshots                                                                                          | SHOULD | Visual regression                                                        |
| FL-TEST-010 | Test `group` and `test` descriptions that reference a class MUST use type interpolation (`'$ClassName'`) instead of hardcoded strings | MUST   | Enables IDE rename-refactoring to update test descriptions automatically |

### 9.1 Test Structure

Unit and widget tests in `test/` MUST mirror the `lib/` structure. Do not subdivide `test/` into `unit/` and `widget/` directories.

```text
test/
├── [feature_name]/
│   ├── bloc/
│   │   ├── [feature]_bloc_test.dart
│   │   ├── [feature]_state_test.dart
│   │   └── [feature]_event_test.dart
│   ├── view/
│   │   └── [feature]_page_test.dart
│   └── widgets/
│       └── [widget_name]_test.dart
└── helpers/
    ├── pump_app.dart
    └── helpers.dart
```

Integration and acceptance tests in `integration_test/` MUST be organized by feature or user journey from the Feature Brief. They MUST NOT mirror the internal `lib/` architecture.

```text
integration_test/
├── [feature_name]/
│   ├── happy_path_test.dart
│   ├── empty_state_test.dart
│   └── error_recovery_test.dart
└── helpers/
    ├── test_app.dart
    └── test_data.dart
```

This separates testing the implementation from testing the requirements: lower-level tests validate code structure and behavior close to the source, while higher-level tests validate user-visible outcomes as a black box.

### 9.2 BLoC Testing

```dart
// test/rewards/bloc/rewards_bloc_test.dart

import 'package:bloc_test/bloc_test.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';

class _MockRewardsRepository extends Mock implements RewardsRepository {}

class _MockUserRepository extends Mock implements UserRepository {}

void main() {
  group('$RewardsBloc', () {
    late RewardsRepository rewardsRepository;
    late UserRepository userRepository;

    setUp(() {
      rewardsRepository = _MockRewardsRepository();
      userRepository = _MockUserRepository();
    });

    RewardsBloc createBloc() {
      return RewardsBloc(
        rewardsRepository: rewardsRepository,
        userRepository: userRepository,
      );
    }

    test('initial state is correct', () {
      expect(
        createBloc().state,
        equals(const RewardsState()),
      );
    });

    group('$RewardsRequested', () {
      blocTest<RewardsBloc, RewardsState>(
        'emits [loading, success] when fetch succeeds',
        setUp: () {
          when(
            () => rewardsRepository.getUserAvailableRewards(any()),
          ).thenAnswer((_) async => []);
          when(() => userRepository.currentUser).thenReturn(mockUser);
        },
        build: createBloc,
        act: (bloc) => bloc.add(
          const RewardsRequested(userId: 'user-1'),
        ),
        expect: () => [
          isA<RewardsState>().having(
            (s) => s.status,
            'status',
            RewardsStatus.loading,
          ),
          isA<RewardsState>().having(
            (s) => s.status,
            'status',
            RewardsStatus.success,
          ),
        ],
      );

      blocTest<RewardsBloc, RewardsState>(
        'emits [loading, failure] when fetch throws',
        setUp: () {
          when(
            () => rewardsRepository.getUserAvailableRewards(any()),
          ).thenThrow(Exception('network error'));
        },
        build: createBloc,
        act: (bloc) => bloc.add(
          const RewardsRequested(userId: 'user-1'),
        ),
        expect: () => [
          isA<RewardsState>().having(
            (s) => s.status,
            'status',
            RewardsStatus.loading,
          ),
          isA<RewardsState>().having(
            (s) => s.status,
            'status',
            RewardsStatus.failure,
          ),
        ],
      );
    });
  });
}
```

### 9.3 Widget Testing

```dart
// test/shops/widgets/shop_card_test.dart

import 'package:flutter_test/flutter_test.dart';

import '../../helpers/pump_app.dart';

void main() {
  group('$ShopCard', () {
    final shop = Shop(
      id: 1,
      name: 'Dutch Bros #42',
      streetAddress: '123 Main St',
      // ...
    );

    testWidgets('displays shop name', (tester) async {
      await tester.pumpApp(ShopCard(shop: shop));

      expect(find.text('Dutch Bros #42'), findsOneWidget);
    });

    testWidgets('calls onTap when tapped', (tester) async {
      var tapped = false;

      await tester.pumpApp(
        ShopCard(
          shop: shop,
          onTap: () => tapped = true,
        ),
      );

      await tester.tap(find.byType(ShopCard));
      expect(tapped, isTrue);
    });
  });
}
```

---

## 10. Performance

| ID          | Requirement                                                                                                  | Level  | Rationale    |
| ----------- | ------------------------------------------------------------------------------------------------------------ | ------ | ------------ |
| FL-PERF-001 | Widgets with compile-time constant parameters MUST use const constructors                                    | MUST   | Widget reuse |
| FL-PERF-002 | Lists MUST use ListView.builder for large data                                                               | MUST   | Memory       |
| FL-PERF-003 | Network images MUST use a caching mechanism (e.g., CachedNetworkImage)                                       | MUST   | Network      |
| FL-PERF-004 | Widgets SHOULD minimize unnecessary rebuilds by extracting static subtrees and using const whenever possible | SHOULD | Performance  |
| FL-PERF-004 | Expensive computations MUST NOT be executed inside build methods                                             | SHOULD | Performance  |

### 10.1 Performance Best Practices

```dart
// Good - const constructor
class MyWidget extends StatelessWidget {
  const MyWidget({super.key, required this.title});
  final String title;

  @override
  Widget build(BuildContext context) {
    return const Text('Static text');
  }
}

// Good - ListView.builder
ListView.builder(
  itemCount: shops.length,
  itemBuilder: (context, index) => ShopCard(
    shop: shops[index],
  ),
)

// Good - cached network image
CachedNetworkImage(
  imageUrl: shop.imageUrl,
  placeholder: (_, __) => const CircularProgressIndicator(),
  errorWidget: (_, __, ___) => const Icon(Icons.error),
)
```

---

## 11. Platform-Specific

| ID          | Requirement                                                                                                       | Level | Rationale     |
| ----------- | ----------------------------------------------------------------------------------------------------------------- | ----- | ------------- |
| FL-PLAT-001 | Platform-specific behavior MUST be implemented via explicit iOS/Android code paths where behavior differs         | MUST  | UX            |
| FL-PLAT-002 | Required runtime permissions on iOS and Android MUST be declared and requested before protected feature access    | MUST  | Functionality |
| FL-PLAT-003 | Release candidates MUST pass automated and/or manual validation on both iOS and Android before production release | MUST  | Quality       |
| FL-PLAT-004 | Platform-specific implementations SHOULD use platform channels                                                    | MUST  | Quality       |

---

## 12. Design System (`app_ui`)

The `packages/app_ui` package is the single source of truth for all visual design tokens and reusable UI components. Widgets and styles MUST NOT hardcode colors, spacing, font sizes, or border radii — they MUST reference the appropriate `app_ui` token class instead.

| ID        | Requirement                                                    | Level | Rationale       |
| --------- | -------------------------------------------------------------- | ----- | --------------- |
| FL-UI-001 | Colors MUST be sourced from `AppColors`                        | MUST  | Brand           |
| FL-UI-002 | Spacing values MUST be sourced from `AppSpacing`               | MUST  | Consistency     |
| FL-UI-003 | Text styles MUST be sourced from `DBTextStyle` or `TextThemeX` | MUST  | Typography      |
| FL-UI-004 | Border radii MUST be sourced from `AppRadius`                  | MUST  | Consistency     |
| FL-UI-005 | Font weights MUST be sourced from `AppFontWeight`              | MUST  | Consistency     |
| FL-UI-006 | Raw color, spacing, and font-weight literals MUST NOT appear   | MUST  | Maintainability |

### 12.1 Colors (`AppColors`)

Defined in `packages/app_ui/lib/src/styles/app_colors.dart`. Prefer semantic names (`primary`, `danger`, `success`, `text`, `disabled`) over literal names (`red`, `blue`). Most colors have `Contrast`, `Shade`, and `Tint` variants.

| Group          | Examples                                                                      |
| -------------- | ----------------------------------------------------------------------------- |
| Brand (blue)   | `primary` (#00416B), `dutchBrosBlue` (#006098), `dutchBrosBlueDark` (#154167) |
| Brand (red)    | `secondary` (#D7282F)                                                         |
| Brand (yellow) | `tertiary` (#FDE021)                                                          |
| Semantic       | `success`, `danger`, `warning`, `disabled`, `focus`, `text`                   |
| Neutral        | `black`, `white`, `transparent`, `dark`, `medium`, `light`, `grey`            |

### 12.2 Spacing (`AppSpacing`)

Defined in `packages/app_ui/lib/src/spacing/app_spacing.dart`. All values are multiples of a 4pt base unit.

| Token | Value |
| ----- | ----- |
| `s1`  | 1     |
| `s2`  | 2     |
| `s4`  | 4     |
| `s8`  | 8     |
| `s12` | 12    |
| `s16` | 16    |
| `s20` | 20    |
| `s24` | 24    |
| `s32` | 32    |
| `s40` | 40    |
| `s44` | 44    |
| `s64` | 64    |

```dart
Padding(padding: const EdgeInsets.all(AppSpacing.s16))   // Good
Padding(padding: const EdgeInsets.all(16))                // Bad
```

### 12.3 Typography (`DBTextStyle`)

Defined in `packages/app_ui/lib/src/typography/app_text_styles.dart`. Access via the `TextThemeX` extension (`Theme.of(context).textTheme.header1`) in widget code, or directly via `DBTextStyle.header1`.

| Style                        | Size | Weight           |
| ---------------------------- | ---- | ---------------- |
| `points`                     | 56   | extraBold        |
| `moneyValue`, `jumbo`        | 42   | extraBold / bold |
| `header1`                    | 27   | bold             |
| `header2`                    | 21   | bold             |
| `header3`                    | 17   | bold             |
| `header4`, `cta`             | 15   | bold             |
| `body`, `bodyBold`           | 16   | regular / bold   |
| `bodySmall`, `bodySmallBold` | 13   | medium / bold    |
| `dbCaption`, `header5`       | 12   | medium / bold    |
| `ctaSmall`                   | 11   | medium           |
| `badge`                      | 10   | bold             |

The `TextStyleX` extension provides `.bold` and `.link` modifiers on any `TextStyle`.

### 12.4 Border Radius (`AppRadius`)

Defined in `packages/app_ui/lib/src/styles/app_border_radius.dart`.

| Constant          | Value | Use                     |
| ----------------- | ----- | ----------------------- |
| `AppRadius.md`    | 12pt  | Cards, inputs           |
| `AppRadius.xxlg`  | 32pt  | Pills, large containers |
| `AppRadius.xxxlg` | 64pt  | Fully-rounded shapes    |

### 12.5 Font Weight (`AppFontWeight`)

Defined in `packages/app_ui/lib/src/typography/app_font_weight.dart`.

| Constant     | Value |
| ------------ | ----- |
| `thin`       | w100  |
| `extraLight` | w200  |
| `light`      | w300  |
| `regular`    | w400  |
| `medium`     | w500  |
| `semiBold`   | w600  |
| `bold`       | w700  |
| `extraBold`  | w800  |
| `black`      | w900  |

---

## Appendix A: Recommended Packages

| Category        | Package                            | Purpose                              |
| --------------- | ---------------------------------- | ------------------------------------ |
| State           | flutter_bloc, bloc                 | State management                     |
| State           | hydrated_bloc                      | Persisted BLoC state                 |
| State           | bloc_concurrency                   | Event transformers                   |
| Models          | equatable                          | Value equality                       |
| Models          | json_serializable, json_annotation | JSON serialization                   |
| Navigation      | go_router                          | Declarative routing                  |
| Network         | http                               | HTTP client                          |
| Linting         | very_good_analysis                 | Lint rules                           |
| Scaffolding     | very_good_cli                      | Project/package scaffold             |
| Code Generation | mason, mason_cli                   | Code generation bricks               |
| Storage         | shared_preferences                 | Simple key-value storage             |
| Storage         | flutter_secure_storage             | Sensitive data (tokens, credentials) |
| Images          | cached_network_image               | Image caching                        |
| Monitoring      | sentry_flutter                     | Error reporting                      |
| Testing         | mocktail, bloc_test                | Mocking, BLoC testing                |

---

## Appendix B: Changelog

| Version | Date       | Changes                                                                                                                                                                      |
| ------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1.0   | 2026-03-26 | Align with layered architecture; remove freezed/Riverpod/fpdart; add class-modifier guidance; expand tooling/testing/navigation rules; tighten json_serializable conventions |
| 1.0.0   | 2026-01-21 | Initial release                                                                                                                                                              |
